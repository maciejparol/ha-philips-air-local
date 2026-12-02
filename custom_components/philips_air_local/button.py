"""Asking the device for its status, and starting a filter's countdown over."""

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from aiophilipsair import FilterCounter, PhilipsAirError

from .const import DOMAIN
from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .entity import (
    PhilipsAirEntity,
    PhilipsAirEntityDescription,
    add_entities_when_known,
    counts,
)

PARALLEL_UPDATES = 1

REQUEST_STATUS = PhilipsAirEntityDescription(
    key="request_status",
    translation_key="request_status",
    entity_category=EntityCategory.DIAGNOSTIC,
    exists_fn=lambda _status, _profile: True,
)


@dataclass(frozen=True, kw_only=True)
class PhilipsAirResetDescription(PhilipsAirEntityDescription, ButtonEntityDescription):
    """A button that starts one filter countdown over."""

    counter: FilterCounter


# Named as the filter sensors are: a purifier cleans its pre-filter, a
# humidifier its one filter.
RESETS = (
    PhilipsAirResetDescription(
        key="reset_filter",
        translation_key="reset_filter",
        entity_category=EntityCategory.CONFIG,
        exists_fn=counts(FilterCounter.REPLACEMENT),
        counter=FilterCounter.REPLACEMENT,
    ),
    PhilipsAirResetDescription(
        key="reset_prefilter",
        translation_key="reset_prefilter",
        entity_category=EntityCategory.CONFIG,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=False),
        counter=FilterCounter.CLEANING,
    ),
    PhilipsAirResetDescription(
        key="reset_filter_cleaning",
        translation_key="reset_filter_cleaning",
        entity_category=EntityCategory.CONFIG,
        exists_fn=counts(FilterCounter.CLEANING, on_humidifier=True),
        counter=FilterCounter.CLEANING,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PhilipsAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the status button at once, the filter ones the device has with its status."""
    async_add_entities(
        [PhilipsAirRequestStatusButton(entry.runtime_data, REQUEST_STATUS)]
    )
    add_entities_when_known(
        entry.runtime_data, async_add_entities, RESETS, PhilipsAirResetButton
    )


class PhilipsAirRequestStatusButton(PhilipsAirEntity, ButtonEntity):
    """Ask the device to send its status now; it checks for firmware to do so."""

    def __init__(
        self,
        coordinator: PhilipsAirCoordinator,
        description: PhilipsAirEntityDescription,
    ) -> None:
        """Set up the button."""
        super().__init__(coordinator, description)

    @property
    def available(self) -> bool:
        """Available while the device answers, status or not."""
        return self.coordinator.device.available

    async def async_press(self) -> None:
        """Ask for the status."""
        try:
            await self.coordinator.device.async_request_status()
        except PhilipsAirError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err


class PhilipsAirResetButton(PhilipsAirEntity, ButtonEntity):
    """Start a filter's countdown over, once the filter is cleaned or replaced."""

    entity_description: PhilipsAirResetDescription

    async def async_press(self) -> None:
        """Set the countdown back to all its hours."""
        try:
            await self.coordinator.device.async_reset_filter(
                self.entity_description.counter
            )
        except PhilipsAirError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
