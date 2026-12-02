"""Diagnostics hide what identifies the device."""

import json

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from lib.tests.fake_device import FakeDevice
from lib.tests.helpers import until

from .conftest import PURIFIER_HOST, PURIFIER_ID, entry_for, set_up


async def test_diagnostics_are_redacted(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    purifier: FakeDevice,
    unload_all: None,
) -> None:
    assert await async_setup_component(hass, "diagnostics", {})
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    await set_up(hass, entry)
    await until(lambda: entry.runtime_data.device.status is not None)

    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert diagnostics["available"] is True
    assert diagnostics["profile"] == {"kind": "purifier", "verified": True}
    assert diagnostics["status"]["D01S05"] == "AC4220/12"
    assert diagnostics["unknown_error_bits"] == []
    assert "D01102" in diagnostics["unknown_keys"]
    text = json.dumps(diagnostics)
    for secret in (PURIFIER_HOST, PURIFIER_ID, "688001000001", "0123456789abcdef"):
        assert secret not in text
    assert diagnostics["info"]["name"] == "**REDACTED**"
