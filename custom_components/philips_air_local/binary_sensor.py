"""Things that need attention: water, filters, errors."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from aiophilipsair import DeviceStatus, ErrorFlag, FilterCounter, Key, ModelProfile

from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .entity import (
    PhilipsAirEntity,
    PhilipsAirEntityDescription,
    add_entities_when_known,
    counts,
    is_humidifier,
)

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PhilipsAirBinarySensorDescription(
    PhilipsAirEntityDescription, BinarySensorEntityDescription
):
    """A problem read from the status."""

    is_on_fn: Callable[[DeviceStatus], bool | None]
    attributes_fn: Callable[[DeviceStatus], Mapping[str, Any]] | None = None


def _due(counter: FilterCounter) -> Callable[[DeviceStatus], bool | None]:
    return lambda status: (
        status.filters[counter].needs_attention if counter in status.filters else None
    )


def _humidifier_errors(status: DeviceStatus, profile: ModelProfile | None) -> bool:
    """Only a humidifier was seen to set these bits."""
    return Key.ERROR_CODE in status and is_humidifier(status, profile)


def _error_flag(flag: ErrorFlag) -> Callable[[DeviceStatus], bool | None]:
    return lambda status: None if status.errors is None else bool(status.errors & flag)


BINARY_SENSORS: tuple[PhilipsAirBinarySensorDescription, ...] = (
    PhilipsAirBinarySensorDescription(
        key="water_tank",
        translation_key="water_tank",
        device_class=BinarySensorDeviceClass.PROBLEM,
        exists_fn=_humidifier_errors,
        is_on_fn=_error_flag(ErrorFlag.WATER_TANK_EMPTY),
    ),
    PhilipsAirBinarySensorDescription(
        key="assembly",
        translation_key="assembly",
        device_class=BinarySensorDeviceClass.PROBLEM,
        exists_fn=_humidifier_errors,
        is_on_fn=_error_flag(ErrorFlag.NOT_ASSEMBLED),
    ),
    PhilipsAirBinarySensorDescription(
        # It stays switched off after the tank is filled, until switched on.
        key="water_shutdown",
        translation_key="water_shutdown",
        device_class=BinarySensorDeviceClass.PROBLEM,
        exists_fn=_humidifier_errors,
        is_on_fn=_error_flag(ErrorFlag.OFF_FOR_LACK_OF_WATER),
    ),
    PhilipsAirBinarySensorDescription(
        key="filter",
        translation_key="filter",
        device_class=BinarySensorDeviceClass.PROBLEM,
        exists_fn=counts(FilterCounter.REPLACEMENT),
        is_on_fn=_due(FilterCounter.REPLACEMENT),
    ),
    PhilipsAirBinarySensorDescription(
        key="prefilter",
        translation_key="prefilter",
        device_class=BinarySensorDeviceClass.PROBLEM,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=False),
        is_on_fn=_due(FilterCounter.CLEANING),
    ),
    PhilipsAirBinarySensorDescription(
        key="filter_cleaning",
        translation_key="filter_cleaning",
        device_class=BinarySensorDeviceClass.PROBLEM,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=True),
        is_on_fn=_due(FilterCounter.CLEANING),
    ),
    PhilipsAirBinarySensorDescription(
        key="unknown_error",
        translation_key="unknown_error",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        exists_fn=lambda status, _: Key.ERROR_CODE in status,
        is_on_fn=lambda status: bool(status.unknown_error_bits),
        attributes_fn=lambda status: {
            "error_code": status.error_code,
            "bits": status.unknown_error_bits,
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PhilipsAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the problem sensors the device has."""
    add_entities_when_known(
        entry.runtime_data, async_add_entities, BINARY_SENSORS, PhilipsAirBinarySensor
    )


class PhilipsAirBinarySensor(PhilipsAirEntity, BinarySensorEntity):
    """On when something needs attention."""

    entity_description: PhilipsAirBinarySensorDescription

    def __init__(
        self,
        coordinator: PhilipsAirCoordinator,
        description: PhilipsAirBinarySensorDescription,
    ) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, description)

    @property
    def is_on(self) -> bool | None:
        """Whether the problem is there."""
        return self.entity_description.is_on_fn(self.status)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Details of the problem, where there are any."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.status)
