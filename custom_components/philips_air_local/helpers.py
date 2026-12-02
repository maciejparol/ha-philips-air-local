"""Sending commands, with errors Home Assistant can show."""

from collections.abc import Mapping

from homeassistant.exceptions import HomeAssistantError

from aiophilipsair import ControlValue, PhilipsAirError

from .const import DOMAIN
from .coordinator import PhilipsAirCoordinator


async def device_command(
    coordinator: PhilipsAirCoordinator, values: Mapping[str, ControlValue]
) -> None:
    """Send settings to the device; it pushes its new status in reply."""
    try:
        await coordinator.device.async_set(values)
    except PhilipsAirError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={"error": str(err)},
        ) from err
