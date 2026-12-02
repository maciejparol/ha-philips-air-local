"""Keeps the entities of one device in step with it, by push."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from aiophilipsair import DeviceStatus, PhilipsAirDevice

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

type PhilipsAirConfigEntry = ConfigEntry[PhilipsAirCoordinator]


class PhilipsAirCoordinator(DataUpdateCoordinator[DeviceStatus | None]):
    """Hands every status the device pushes to the entities.

    Nothing is polled: the device pushes its status when it changes, and the
    library keeps the observation alive and tells when the device goes away.
    """

    config_entry: PhilipsAirConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: PhilipsAirConfigEntry,
        device: PhilipsAirDevice,
    ) -> None:
        """Wrap a device that is already started."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {device.host}",
            update_interval=None,
        )
        self.device = device
        self.data = device.status
        self._issue_id = f"no_status_{entry.entry_id}"
        self._issue_raised = False
        # One left from before a restart is no longer known to be true.
        ir.async_delete_issue(hass, DOMAIN, self._issue_id)
        self._remove_listener = device.add_listener(self._device_changed)

    @callback
    def _device_changed(self) -> None:
        status = self.device.status
        if status is not None:
            self._update_device_registry(status)
        self._update_status_issue()
        self.async_set_updated_data(status)

    @callback
    def _update_status_issue(self) -> None:
        """Tell the user, in Repairs, while the device keeps its status from us."""
        overdue = self.device.status_overdue
        if overdue == self._issue_raised:
            return
        self._issue_raised = overdue
        if not overdue:
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self._issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="no_status",
            translation_placeholders={
                "name": self.config_entry.title,
                "host": self.device.host,
            },
        )

    @callback
    def _update_device_registry(self, status: DeviceStatus) -> None:
        """Keep firmware and Wi-Fi versions on the device page current."""
        info = self.device.info
        if info is None:
            return
        registry = dr.async_get(self.hass)
        entry = registry.async_get_device_by_identifier(
            (DOMAIN, info.device_id), self.config_entry.entry_id
        )
        if entry is None:
            return
        if (entry.sw_version, entry.hw_version) != (
            status.firmware,
            status.wifi_version,
        ):
            registry.async_update_device(
                entry.id, sw_version=status.firmware, hw_version=status.wifi_version
            )

    async def async_shutdown(self) -> None:
        """Stop watching the device."""
        self._remove_listener()
        ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
        await self.device.async_stop()
        await super().async_shutdown()
