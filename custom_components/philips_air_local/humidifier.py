"""A humidifier, with its modes and target humidity."""

from typing import Any

from homeassistant.components.humidifier import (
    HumidifierAction,
    HumidifierDeviceClass,
    HumidifierEntity,
    HumidifierEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from aiophilipsair import (
    ControlValue,
    DeviceStatus,
    Key,
    ModelProfile,
)

from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .entity import (
    PhilipsAirEntity,
    PhilipsAirEntityDescription,
    add_entities_when_known,
    is_humidifier,
)
from .helpers import device_command

PARALLEL_UPDATES = 1

DEFAULT_RANGE = (30, 70, 5)


def _is_humidifier(status: DeviceStatus, profile: ModelProfile | None) -> bool:
    return Key.POWER in status and is_humidifier(status, profile)


HUMIDIFIER = PhilipsAirEntityDescription(
    key="humidifier", name=None, exists_fn=_is_humidifier
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PhilipsAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the humidifier."""
    add_entities_when_known(
        entry.runtime_data, async_add_entities, (HUMIDIFIER,), PhilipsAirHumidifier
    )


class PhilipsAirHumidifier(PhilipsAirEntity, HumidifierEntity):
    """The humidifier: on/off, modes, target humidity, what it is doing."""

    _attr_device_class = HumidifierDeviceClass.HUMIDIFIER
    _attr_translation_key = "humidifier"

    def __init__(
        self,
        coordinator: PhilipsAirCoordinator,
        description: PhilipsAirEntityDescription,
    ) -> None:
        """Set up the humidifier with what the model can do."""
        super().__init__(coordinator, description)
        profile = self.profile
        self._modes = dict(profile.modes) if profile else {}
        low, high, self._step = (
            profile.humidity_range if profile else None
        ) or DEFAULT_RANGE
        self._attr_min_humidity, self._attr_max_humidity = low, high
        self._attr_target_humidity_step = self._step
        if self._modes:
            self._attr_supported_features = HumidifierEntityFeature.MODES
            self._attr_available_modes = list(self._modes)

    @property
    def is_on(self) -> bool | None:
        """Whether the humidifier is switched on."""
        power = self.status.int_value(Key.POWER)
        return None if power is None else power != 0

    @property
    def action(self) -> HumidifierAction | None:
        """Off, idle (a fault stops it, such as an empty tank) or humidifying."""
        if not self.is_on:
            return HumidifierAction.OFF
        if self.status.stopped_by_fault:
            return HumidifierAction.IDLE
        return HumidifierAction.HUMIDIFYING

    @property
    def mode(self) -> str | None:
        """The current mode."""
        mode = self.status.int_value(Key.MODE)
        return next(
            (name for name, value in self._modes.items() if value == mode), None
        )

    @property
    def current_humidity(self) -> float | None:
        """The humidity the device measures."""
        return self.status.int_value(Key.HUMIDITY)

    @property
    def target_humidity(self) -> float | None:
        """The humidity the device aims for: in manual modes, the most it goes to."""
        return self.status.int_value(Key.TARGET_HUMIDITY)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start."""
        await device_command(self.coordinator, {Key.POWER: 1})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop."""
        await device_command(self.coordinator, {Key.POWER: 0})

    async def async_set_mode(self, mode: str) -> None:
        """Change the mode."""
        await device_command(self.coordinator, {Key.MODE: self._modes[mode]})

    async def async_set_humidity(self, humidity: int) -> None:
        """Aim for a humidity, rounded to the steps the device takes.

        Only one mode keeps a target. A device seen to switch to it when a
        target is set in another gets the target alone, as each setting a
        command carries may cost a beep; any other gets that mode too, unless
        in it already.
        """
        stepped = round(humidity / self._step) * self._step
        target = max(self.min_humidity, min(self.max_humidity, stepped))
        values: dict[str, ControlValue] = {Key.TARGET_HUMIDITY: int(target)}
        profile = self.profile
        target_mode = profile.target_humidity_mode if profile else None
        if (
            profile is not None
            and not profile.target_sets_mode
            and target_mode is not None
            and target_mode in self._modes
            and self.mode != target_mode
        ):
            values[Key.MODE] = self._modes[target_mode]
        await device_command(self.coordinator, values)
