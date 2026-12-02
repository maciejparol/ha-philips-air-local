"""Philips air purifiers and humidifiers over the local network.

Each device is reached directly over encrypted CoAP, with no cloud account,
through the aiophilipsair library.
"""

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from aiophilipsair import PhilipsAirDevice, PhilipsAirError

from .const import CONF_REQUEST_STATUS, DEFAULT_REQUEST_STATUS, DOMAIN
from .coordinator import PhilipsAirConfigEntry, PhilipsAirCoordinator
from .frontend import async_register_frontend

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.FAN,
    Platform.HUMIDIFIER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Offer the dashboard, which shows every device."""
    await async_register_frontend(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PhilipsAirConfigEntry) -> bool:
    """Start watching the device of an entry."""
    device = PhilipsAirDevice(
        entry.data[CONF_HOST],
        request_status=entry.options.get(CONF_REQUEST_STATUS, DEFAULT_REQUEST_STATUS),
    )
    try:
        info = await device.async_start()
    except PhilipsAirError as err:
        await device.async_stop()
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"host": entry.data[CONF_HOST], "error": str(err)},
        ) from err
    if info.device_id != entry.unique_id:
        await device.async_stop()
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="other_device",
            translation_placeholders={
                "host": entry.data[CONF_HOST],
                "model": info.model,
            },
        )

    coordinator = PhilipsAirCoordinator(hass, entry, device)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PhilipsAirConfigEntry) -> bool:
    """Remove the entities; the coordinator then stops watching the device."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
