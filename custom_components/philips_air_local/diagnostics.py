"""Diagnostics: the raw status, which is also how a new model gets described."""

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from aiophilipsair import Key

from .coordinator import PhilipsAirConfigEntry

# Identify one device or its owner; the model and the product id do not.
TO_REDACT = {
    CONF_HOST,
    "device_id",
    "name",
    Key.DEVICE_ID,
    Key.NAME,
    Key.SERIAL_NUMBER,
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PhilipsAirConfigEntry
) -> dict[str, Any]:
    """Return the device's info, its raw status and what is understood of it."""
    device = entry.runtime_data.device
    status = device.status
    profile = device.profile
    known = {str(key) for key in Key}
    return {
        "entry": async_redact_data(
            {"data": dict(entry.data), "options": dict(entry.options)}, TO_REDACT
        ),
        "available": device.available,
        "info": async_redact_data(asdict(device.info), TO_REDACT)
        if device.info
        else None,
        "profile": (
            {"kind": profile.kind, "verified": profile.verified}
            if profile is not None
            else None
        ),
        "status": async_redact_data(dict(status), TO_REDACT)
        if status is not None
        else None,
        "unknown_keys": sorted(set(status) - known) if status is not None else None,
        "unknown_error_bits": status.unknown_error_bits if status is not None else None,
    }
