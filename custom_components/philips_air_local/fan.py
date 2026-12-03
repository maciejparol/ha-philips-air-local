"""A purifier, as a fan with presets and speeds."""

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.percentage import (
    percentage_to_ranged_value,
    ranged_value_to_percentage,
)

from aiophilipsair import ControlValue, DeviceKind, DeviceStatus, Key, ModelProfile

from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .entity import (
    PhilipsAirEntity,
    PhilipsAirEntityDescription,
    add_entities_when_known,
)
from .helpers import device_command

PARALLEL_UPDATES = 1


def _is_purifier(status: DeviceStatus, profile: ModelProfile | None) -> bool:
    if Key.POWER not in status:
        return False
    if profile is not None:
        return profile.kind is DeviceKind.PURIFIER
    return Key.PM25 in status and Key.TARGET_HUMIDITY not in status


FAN = PhilipsAirEntityDescription(key="fan", name=None, exists_fn=_is_purifier)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PhilipsAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the purifier."""
    add_entities_when_known(
        entry.runtime_data, async_add_entities, (FAN,), PhilipsAirFan
    )


class PhilipsAirFan(PhilipsAirEntity, FanEntity):
    """The purifier: on/off, its presets and its manual speeds."""

    _attr_translation_key = "purifier"

    def __init__(
        self,
        coordinator: PhilipsAirCoordinator,
        description: PhilipsAirEntityDescription,
    ) -> None:
        """Set up the fan with what the model can do."""
        super().__init__(coordinator, description)
        profile = self.profile
        self._modes = dict(profile.modes) if profile else {}
        self._speeds = profile.speeds if profile else ()
        features = FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF
        if self._modes:
            features |= FanEntityFeature.PRESET_MODE
            self._attr_preset_modes = list(self._modes)
        if self._speeds:
            features |= FanEntityFeature.SET_SPEED
            self._attr_speed_count = len(self._speeds)
        self._attr_supported_features = features

    @property
    def is_on(self) -> bool | None:
        """Whether the purifier runs."""
        power = self.status.int_value(Key.POWER)
        return None if power is None else power != 0

    @property
    def preset_mode(self) -> str | None:
        """The preset, or None while a manual speed is set."""
        mode = self.status.int_value(Key.MODE)
        return next(
            (name for name, value in self._modes.items() if value == mode), None
        )

    @property
    def percentage(self) -> int | None:
        """The manual speed, as a percentage; None while a preset runs."""
        mode = self.status.int_value(Key.MODE)
        if not self.is_on:
            return 0
        if mode not in self._speeds:
            return None
        return ranged_value_to_percentage(
            (1, len(self._speeds)), self._speeds.index(mode) + 1
        )

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Start, optionally at a speed or with a preset."""
        if preset_mode is not None:
            await self._run(self._modes[preset_mode])
        elif percentage is not None and percentage > 0 and self._speeds:
            await self._run(self._speed_for(percentage))
        else:
            await device_command(self.coordinator, {Key.POWER: 1})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop."""
        await device_command(self.coordinator, {Key.POWER: 0})

    async def async_set_percentage(self, percentage: int) -> None:
        """Run at a manual speed; 0 stops the purifier."""
        if percentage == 0:
            await self.async_turn_off()
            return
        await self._run(self._speed_for(percentage))

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Run with a preset."""
        await self._run(self._modes[preset_mode])

    async def _run(self, mode: int) -> None:
        """Run in a preset or at a speed, switching the purifier on if off.

        The power goes along only then: an AC4220 beeps for every command
        that carries it, even when on already, and for none that changes
        only its preset or speed.
        """
        values: dict[str, ControlValue] = {Key.MODE: mode}
        if not self.is_on:
            values = {Key.POWER: 1, **values}
        await device_command(self.coordinator, values)

    def _speed_for(self, percentage: int) -> int:
        step = round(percentage_to_ranged_value((1, len(self._speeds)), percentage))
        return self._speeds[max(1, min(step, len(self._speeds))) - 1]
