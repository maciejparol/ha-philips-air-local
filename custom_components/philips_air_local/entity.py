"""Base of every entity of the integration."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from homeassistant.const import CONF_MAC
from homeassistant.core import callback
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from aiophilipsair import DeviceKind, DeviceStatus, FilterCounter, Key, ModelProfile

from .const import DOMAIN, MANUFACTURER
from .coordinator import PhilipsAirCoordinator


class PhilipsAirEntity(CoordinatorEntity[PhilipsAirCoordinator]):
    """An entity of one device."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: PhilipsAirCoordinator, description: EntityDescription
    ) -> None:
        """Set up the entity for the coordinator's device."""
        super().__init__(coordinator)
        self.entity_description = description
        info = coordinator.device.info
        assert info is not None  # noqa: S101 - the device is started before any entity
        self._attr_unique_id = f"{info.device_id}-{description.key}"
        status = coordinator.data
        mac = coordinator.config_entry.data.get(CONF_MAC)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, info.device_id)},
            connections={(CONNECTION_NETWORK_MAC, mac)} if mac else set(),
            manufacturer=MANUFACTURER,
            model=info.model.split("/", 1)[0] or None,
            model_id=info.model or None,
            name=info.name or info.model,
            sw_version=status.firmware if status is not None else None,
            hw_version=status.wifi_version if status is not None else None,
            serial_number=(
                status.str_value(Key.SERIAL_NUMBER) if status is not None else None
            ),
        )

    @property
    def status(self) -> DeviceStatus:
        """The latest status; only read while the entity is available."""
        status = self.coordinator.data
        assert status is not None  # noqa: S101 - see available
        return status

    @property
    def profile(self) -> ModelProfile | None:
        """What the model can do."""
        return self.coordinator.device.profile

    @property
    def available(self) -> bool:
        """Available while the device answers and sends its status.

        A device that answers but keeps its status from us, though asked, has
        values that are no longer known to be true.
        """
        device = self.coordinator.device
        return (
            device.available
            and not device.status_overdue
            and self.coordinator.data is not None
        )


type ExistsFn = Callable[[DeviceStatus, ModelProfile | None], bool]


def is_humidifier(status: DeviceStatus, profile: ModelProfile | None) -> bool:
    """Whether the device humidifies: from its profile, else from its status."""
    if profile is not None:
        return profile.kind is DeviceKind.HUMIDIFIER
    return Key.TARGET_HUMIDITY in status


def counts(counter: FilterCounter, *, on_humidifier: bool | None = None) -> ExistsFn:
    """The device has the entity when it counts down to this filter care.

    A purifier cleans its pre-filter and a humidifier its one filter, so
    ``on_humidifier`` keeps an entity named for one of them to that kind.
    """

    def exists(status: DeviceStatus, profile: ModelProfile | None) -> bool:
        if counter not in status.filters:
            return False
        return on_humidifier is None or is_humidifier(status, profile) == on_humidifier

    return exists


@dataclass(frozen=True, kw_only=True)
class PhilipsAirEntityDescription(EntityDescription):
    """What every description of the integration says on top of Home Assistant's."""

    # Whether the device has this entity, judged from its status and profile.
    exists_fn: ExistsFn


def add_entities_when_known[DescriptionT: PhilipsAirEntityDescription](
    coordinator: PhilipsAirCoordinator,
    async_add_entities: AddConfigEntryEntitiesCallback,
    descriptions: Iterable[DescriptionT],
    entity_class: Callable[[PhilipsAirCoordinator, DescriptionT], Entity],
) -> None:
    """Add each entity as soon as the device's status shows it has it.

    A device that has not sent its status yet gets its entities when it does,
    so a silent humidifier does not hold up Home Assistant's start.
    """
    pending = list(descriptions)

    @callback
    def add_known() -> None:
        status = coordinator.data
        if status is None or not pending:
            return
        profile = coordinator.device.profile
        known = [d for d in pending if d.exists_fn(status, profile)]
        if known:
            for description in known:
                pending.remove(description)
            async_add_entities(entity_class(coordinator, d) for d in known)

    add_known()
    coordinator.config_entry.async_on_unload(coordinator.async_add_listener(add_known))
