"""On/off settings of the device."""

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from aiophilipsair import DeviceStatus, Key, ModelProfile

from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .entity import (
    ExistsFn,
    PhilipsAirEntity,
    PhilipsAirEntityDescription,
    add_entities_when_known,
)
from .helpers import device_command

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class PhilipsAirSwitchDescription(PhilipsAirEntityDescription, SwitchEntityDescription):
    """A setting the profile lists as a switch."""

    status_key: Key


def _in_profile(key: Key) -> ExistsFn:
    def exists(status: DeviceStatus, profile: ModelProfile | None) -> bool:
        return profile is not None and key in profile.switches and key in status

    return exists


SWITCHES: tuple[PhilipsAirSwitchDescription, ...] = tuple(
    PhilipsAirSwitchDescription(
        key=name,
        translation_key=name,
        entity_category=EntityCategory.CONFIG,
        status_key=key,
        exists_fn=_in_profile(key),
    )
    for name, key in (
        ("child_lock", Key.CHILD_LOCK),
        ("beep", Key.BEEP),
        ("auto_plus", Key.AUTO_PLUS),
        ("standby_sensors", Key.STANDBY_SENSORS),
        ("auto_quickdry", Key.AUTO_QUICKDRY),
        ("quickdry", Key.QUICKDRY),
    )
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PhilipsAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the switches the model has."""
    add_entities_when_known(
        entry.runtime_data, async_add_entities, SWITCHES, PhilipsAirSwitch
    )


class PhilipsAirSwitch(PhilipsAirEntity, SwitchEntity):
    """One on/off setting."""

    entity_description: PhilipsAirSwitchDescription

    def __init__(
        self,
        coordinator: PhilipsAirCoordinator,
        description: PhilipsAirSwitchDescription,
    ) -> None:
        """Set up the switch."""
        super().__init__(coordinator, description)

    @property
    def is_on(self) -> bool | None:
        """Whether the setting is on: any value but 0."""
        value = self.status.int_value(self.entity_description.status_key)
        return None if value is None else value != 0

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the setting on, with the value the model uses for on."""
        profile = self.profile
        assert profile is not None  # noqa: S101 - see _in_profile
        key = self.entity_description.status_key
        await device_command(self.coordinator, {key: profile.switches[key]})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the setting off."""
        await device_command(self.coordinator, {self.entity_description.status_key: 0})
