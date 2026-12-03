"""Settings with a few choices: timer, lights, what the display shows."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from aiophilipsair import DeviceStatus, Key, ModelProfile
from aiophilipsair.models import TIMER_HOURS

from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .entity import (
    PhilipsAirEntity,
    PhilipsAirEntityDescription,
    add_entities_when_known,
)
from .helpers import device_command

PARALLEL_UPDATES = 1

TIMER_OPTIONS: Mapping[str, int] = {
    ("off" if hours == 0 else f"{hours}h"): value
    for hours, value in TIMER_HOURS.items()
}


@dataclass(frozen=True, kw_only=True)
class PhilipsAirSelectDescription(PhilipsAirEntityDescription, SelectEntityDescription):
    """A setting whose values the profile names."""

    status_key: Key
    options_fn: Callable[[ModelProfile], Mapping[str, int]]


def _choices(
    key: Key, options_fn: Callable[[ModelProfile], Mapping[str, int]]
) -> Callable[[DeviceStatus, ModelProfile | None], bool]:
    return lambda status, profile: (
        profile is not None and bool(options_fn(profile)) and key in status
    )


def _timer(profile: ModelProfile) -> Mapping[str, int]:
    return TIMER_OPTIONS if profile.timer else {}


SELECTS: tuple[PhilipsAirSelectDescription, ...] = tuple(
    PhilipsAirSelectDescription(
        key=name,
        translation_key=name,
        entity_category=EntityCategory.CONFIG,
        status_key=key,
        options_fn=options_fn,
        exists_fn=_choices(key, options_fn),
    )
    for name, key, options_fn in (
        ("timer", Key.TIMER, _timer),
        ("display_backlight", Key.DISPLAY_BACKLIGHT, lambda p: p.backlight),
        ("lamp_mode", Key.LAMP_MODE, lambda p: p.lamp_modes),
        ("ambient_light_mode", Key.AMBIENT_LIGHT_MODE, lambda p: p.ambient_light_modes),
        ("preferred_index", Key.PREFERRED_INDEX, lambda p: p.preferred_indices),
    )
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PhilipsAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the selects the model has."""
    add_entities_when_known(
        entry.runtime_data, async_add_entities, SELECTS, PhilipsAirSelect
    )


class PhilipsAirSelect(PhilipsAirEntity, SelectEntity):
    """One setting with named values."""

    entity_description: PhilipsAirSelectDescription

    def __init__(
        self,
        coordinator: PhilipsAirCoordinator,
        description: PhilipsAirSelectDescription,
    ) -> None:
        """Set up the select with the model's options."""
        super().__init__(coordinator, description)
        assert self.profile is not None  # noqa: S101 - see _choices
        self._values = dict(description.options_fn(self.profile))
        self._attr_options = list(self._values)

    @property
    def current_option(self) -> str | None:
        """The option whose value the device reports, if it is a known one."""
        value = self.status.int_value(self.entity_description.status_key)
        return next((name for name, v in self._values.items() if v == value), None)

    async def async_select_option(self, option: str) -> None:
        """Write the option's value, unless the device already reports it.

        An AC4220 switches its preferred index at every write, whatever the
        value, so writing the one it shows would switch it away.
        """
        if option == self.current_option:
            return
        await device_command(
            self.coordinator, {self.entity_description.status_key: self._values[option]}
        )
