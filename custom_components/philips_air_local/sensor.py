"""Measurements, filter life and diagnostics."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import math

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfInformation,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from aiophilipsair import (
    AirQuality,
    DeviceKind,
    DeviceStatus,
    FilterCounter,
    Key,
    ModelProfile,
)

from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .entity import (
    PhilipsAirEntity,
    PhilipsAirEntityDescription,
    add_entities_when_known,
    counts,
)

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PhilipsAirSensorDescription(PhilipsAirEntityDescription, SensorEntityDescription):
    """A sensor reading one value of the status."""

    value_fn: Callable[[DeviceStatus, ModelProfile | None], StateType | datetime]


def has(key: Key) -> Callable[[DeviceStatus, ModelProfile | None], bool]:
    """The device has the entity when its status has the key."""
    return lambda status, _: key in status


def has_on(
    key: Key, kind: DeviceKind
) -> Callable[[DeviceStatus, ModelProfile | None], bool]:
    """The device has the entity when it has the key and is of this kind.

    A humidifier reports the purifier's keys too, with values that mean
    nothing, so a purifier's measurement is shown only on purifiers.
    """
    return lambda status, profile: (
        key in status and (profile is None or profile.kind is kind)
    )


type ValueFn = Callable[[DeviceStatus, ModelProfile | None], StateType]


def _hours_left(counter: FilterCounter) -> ValueFn:
    return lambda status, _: (
        status.filters[counter].hours_left if counter in status.filters else None
    )


def _percent_left(counter: FilterCounter) -> ValueFn:
    """Percent left, rounded up as the Air+ app does: 0 % only at 0 hours."""
    return lambda status, _: (
        math.ceil(status.filters[counter].percent_left)
        if counter in status.filters
        else None
    )


def _last_restart(status: DeviceStatus, _: ModelProfile | None) -> datetime | None:
    uptime = status.uptime
    if uptime is None:
        return None
    # To the minute, so the state does not change with every status.
    return (dt_util.utcnow() - uptime).replace(second=0, microsecond=0)


def _counts_fan_steps(status: DeviceStatus, profile: ModelProfile | None) -> bool:
    return Key.FAN_STEP in status and profile is not None and bool(profile.fan_steps)


def _fan_speed(status: DeviceStatus, profile: ModelProfile | None) -> int | None:
    """The speed the fan runs at now, whatever the mode: 0 when it stands."""
    if status.int_value(Key.POWER) == 0:
        return 0
    if profile is None:
        return None
    return profile.fan_speed(status.int_value(Key.FAN_STEP))


SENSORS: tuple[PhilipsAirSensorDescription, ...] = (
    PhilipsAirSensorDescription(
        key="pm25",
        device_class=SensorDeviceClass.PM25,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=has_on(Key.PM25, DeviceKind.PURIFIER),
        value_fn=lambda status, _: status.int_value(Key.PM25),
    ),
    PhilipsAirSensorDescription(
        key="allergen_index",
        translation_key="allergen_index",
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=has_on(Key.ALLERGEN_INDEX, DeviceKind.PURIFIER),
        value_fn=lambda status, _: status.int_value(Key.ALLERGEN_INDEX),
    ),
    PhilipsAirSensorDescription(
        key="air_quality",
        translation_key="air_quality",
        device_class=SensorDeviceClass.ENUM,
        options=[quality.value for quality in AirQuality],
        exists_fn=has_on(Key.ALLERGEN_INDEX, DeviceKind.PURIFIER),
        value_fn=lambda status, _: status.air_quality,
    ),
    PhilipsAirSensorDescription(
        key="gas_level",
        translation_key="gas_level",
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=has_on(Key.GAS_LEVEL, DeviceKind.PURIFIER),
        value_fn=lambda status, _: status.int_value(Key.GAS_LEVEL),
    ),
    PhilipsAirSensorDescription(
        key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=has(Key.HUMIDITY),
        value_fn=lambda status, _: status.int_value(Key.HUMIDITY),
    ),
    PhilipsAirSensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        exists_fn=has(Key.TEMPERATURE_TENTHS),
        value_fn=lambda status, _: status.temperature,
    ),
    PhilipsAirSensorDescription(
        key="fan_speed",
        translation_key="fan_speed",
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=_counts_fan_steps,
        value_fn=_fan_speed,
    ),
    PhilipsAirSensorDescription(
        key="timer_remaining",
        translation_key="timer_remaining",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        exists_fn=has(Key.TIMER_REMAINING),
        value_fn=lambda status, _: status.int_value(Key.TIMER_REMAINING),
    ),
    PhilipsAirSensorDescription(
        key="filter_hours_left",
        translation_key="filter_hours_left",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=counts(FilterCounter.REPLACEMENT),
        value_fn=_hours_left(FilterCounter.REPLACEMENT),
    ),
    PhilipsAirSensorDescription(
        key="filter_life",
        translation_key="filter_life",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=counts(FilterCounter.REPLACEMENT),
        value_fn=_percent_left(FilterCounter.REPLACEMENT),
    ),
    PhilipsAirSensorDescription(
        key="prefilter_hours_left",
        translation_key="prefilter_hours_left",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=False),
        value_fn=_hours_left(FilterCounter.CLEANING),
    ),
    PhilipsAirSensorDescription(
        key="prefilter_cleaning",
        translation_key="prefilter_cleaning",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=False),
        value_fn=_percent_left(FilterCounter.CLEANING),
    ),
    PhilipsAirSensorDescription(
        key="filter_cleaning_hours_left",
        translation_key="filter_cleaning_hours_left",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=True),
        value_fn=_hours_left(FilterCounter.CLEANING),
    ),
    PhilipsAirSensorDescription(
        key="filter_cleaning",
        translation_key="filter_cleaning",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=True),
        value_fn=_percent_left(FilterCounter.CLEANING),
    ),
    PhilipsAirSensorDescription(
        key="rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        exists_fn=has(Key.RSSI),
        value_fn=lambda status, _: status.rssi,
    ),
    PhilipsAirSensorDescription(
        key="last_restart",
        translation_key="last_restart",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        exists_fn=has(Key.UPTIME_MS),
        value_fn=_last_restart,
    ),
    PhilipsAirSensorDescription(
        key="error_code",
        translation_key="error_code",
        entity_category=EntityCategory.DIAGNOSTIC,
        exists_fn=has(Key.ERROR_CODE),
        value_fn=lambda status, _: status.error_code,
    ),
    PhilipsAirSensorDescription(
        key="free_memory",
        translation_key="free_memory",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        exists_fn=has(Key.FREE_MEMORY),
        value_fn=lambda status, _: status.int_value(Key.FREE_MEMORY),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PhilipsAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors the device has."""
    add_entities_when_known(
        entry.runtime_data, async_add_entities, SENSORS, PhilipsAirSensor
    )


class PhilipsAirSensor(PhilipsAirEntity, SensorEntity):
    """One value of the status."""

    entity_description: PhilipsAirSensorDescription

    def __init__(
        self,
        coordinator: PhilipsAirCoordinator,
        description: PhilipsAirSensorDescription,
    ) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, description)

    @property
    def native_value(self) -> StateType | datetime:
        """The value from the latest status."""
        return self.entity_description.value_fn(self.status, self.profile)
