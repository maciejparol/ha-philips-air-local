"""Setting up and unloading an entry."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_MAC
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry

from aiophilipsair import device as device_module
from custom_components.philips_air_local.const import CONF_REQUEST_STATUS, DOMAIN
from lib.tests.fake_device import FakeDevice
from lib.tests.helpers import until

from .conftest import (
    HUMIDIFIER_HOST,
    PURIFIER_HOST,
    PURIFIER_ID,
    entry_for,
    set_up,
)


async def test_set_up_and_unload(
    hass: HomeAssistant, purifier: FakeDevice, device_registry: dr.DeviceRegistry
) -> None:
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    await until(lambda: hass.states.get("fan.test") is not None)
    device = device_registry.async_get_device_by_identifier(
        ("philips_air_local", PURIFIER_ID), entry.entry_id
    )
    assert device is not None
    assert device.manufacturer == "Philips"
    assert device.model == "AC4220"
    assert device.model_id == "AC4220/12"
    assert device.sw_version == "0.2.3"
    assert device.hw_version == "AWS_Philips_AIR_Combo@86"
    assert device.connections == set()  # added by its address

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    unloaded = hass.config_entries.async_get_entry(entry.entry_id)
    assert unloaded is not None
    assert unloaded.state is ConfigEntryState.NOT_LOADED
    fan = hass.states.get("fan.test")
    assert fan is not None
    assert fan.state == "unavailable"


async def test_a_device_found_on_the_network_has_its_mac_address(
    hass: HomeAssistant,
    purifier: FakeDevice,
    device_registry: dr.DeviceRegistry,
    unload_all: None,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=PURIFIER_ID,
        title="Device",
        data={CONF_HOST: PURIFIER_HOST, CONF_MAC: "c8:93:46:aa:bb:cc"},
    )
    await set_up(hass, entry)
    await until(lambda: hass.states.get("fan.test") is not None)

    # Home Assistant's DHCP watcher finds it by this at a new address.
    device = device_registry.async_get_device_by_connection(
        (dr.CONNECTION_NETWORK_MAC, "c8:93:46:aa:bb:cc"), entry.entry_id
    )
    assert device is not None
    assert device.identifiers == {(DOMAIN, PURIFIER_ID)}


async def test_a_purifiers_pre_filter_becomes_its_filter_cleaning(
    hass: HomeAssistant,
    purifier: FakeDevice,
    entity_registry: er.EntityRegistry,
    unload_all: None,
) -> None:
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    assert entry.minor_version == 1
    entry.add_to_hass(hass)
    # As an earlier version registered them.
    before = {
        "sensor": ["prefilter_cleaning", "prefilter_hours_left"],
        "binary_sensor": ["prefilter"],
        "button": ["reset_prefilter", "reset_filter"],
    }
    for domain, keys in before.items():
        for key in keys:
            entity_registry.async_get_or_create(
                domain,
                DOMAIN,
                f"{PURIFIER_ID}-{key}",
                config_entry=entry,
                suggested_object_id=f"kept_{key}",
            )

    await hass.config_entries.async_setup(entry.entry_id)
    await until(lambda: hass.states.get("fan.test") is not None)

    assert entry.minor_version == 2
    for entity_id, key in (
        ("sensor.kept_prefilter_cleaning", "filter_cleaning"),
        ("sensor.kept_prefilter_hours_left", "filter_cleaning_hours_left"),
        ("binary_sensor.kept_prefilter", "filter_cleaning"),
        ("button.kept_reset_prefilter", "reset_filter_cleaning"),
        ("button.kept_reset_filter", "reset_filter"),
    ):
        registered = entity_registry.async_get(entity_id)
        assert registered is not None, entity_id
        assert registered.unique_id == f"{PURIFIER_ID}-{key}"
    # Its history goes on, under the name a humidifier's has.
    kept = hass.states.get("sensor.kept_prefilter_cleaning")
    assert kept is not None
    assert kept.state == "87"
    assert kept.name == "Test Filter cleaning"
    assert hass.states.get("sensor.test_filter_cleaning") is None  # not made twice


async def test_an_entry_from_a_later_version_is_not_set_up(
    hass: HomeAssistant, purifier: FakeDevice
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=PURIFIER_ID, version=2, data={CONF_HOST: PURIFIER_HOST}
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)

    assert entry.state is ConfigEntryState.MIGRATION_ERROR


async def test_a_silent_address_is_retried(
    hass: HomeAssistant, network: object
) -> None:
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "does not answer" in (entry.reason or "")


async def test_another_device_at_the_address_is_retried(
    hass: HomeAssistant, humidifier: FakeDevice
) -> None:
    entry = entry_for(HUMIDIFIER_HOST, PURIFIER_ID, **{CONF_REQUEST_STATUS: False})
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "HU5710/00" in (entry.reason or "")


async def test_a_status_kept_from_us_is_a_repair_until_it_comes(
    hass: HomeAssistant,
    purifier: FakeDevice,
    unload_all: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(device_module, "STATUS_OVERDUE_AFTER", 0.3)
    purifier.ignore_registrations = 1_000  # every place taken by others
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    issue_id = f"no_status_{entry.entry_id}"
    issues = ir.async_get(hass)
    # One left from before a restart is not trusted.
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="no_status",
    )
    await set_up(hass, entry)
    assert issues.async_get_issue(DOMAIN, issue_id) is None

    await until(lambda: issues.async_get_issue(DOMAIN, issue_id) is not None)
    issue = issues.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.translation_placeholders == {"name": "Device", "host": PURIFIER_HOST}

    purifier.ignore_registrations = 0  # a place freed itself
    await until(lambda: purifier.observers)
    purifier.change(D03221=9)
    await until(lambda: issues.async_get_issue(DOMAIN, issue_id) is None)
    assert hass.states.get("fan.test") is not None


async def test_a_device_that_falls_silent_is_unavailable_until_it_speaks(
    hass: HomeAssistant,
    purifier: FakeDevice,
    unload_all: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(device_module, "SILENCE_LIMIT", 0.4)
    monkeypatch.setattr(device_module, "STATUS_OVERDUE_AFTER", 0.4)
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    issue_id = f"no_status_{entry.entry_id}"
    issues = ir.async_get(hass)
    await set_up(hass, entry)

    def fan() -> str | None:
        state = hass.states.get("fan.test")
        return None if state is None else state.state

    await until(lambda: fan() == "on")

    # It stops pushing to anyone and stays silent though asked.
    purifier.ignore_registrations = 1_000
    purifier.observers.clear()
    await until(lambda: fan() == "unavailable", seconds=3)
    assert issues.async_get_issue(DOMAIN, issue_id) is not None
    # The way to ask by hand stays.
    button = hass.states.get("button.test_request_status")
    assert button is not None
    assert button.state != "unavailable"

    purifier.ignore_registrations = 0
    await until(lambda: purifier.observers)
    purifier.change(D03221=9)
    await until(lambda: fan() == "on")
    assert issues.async_get_issue(DOMAIN, issue_id) is None


async def test_unloading_takes_the_repair_away(
    hass: HomeAssistant,
    purifier: FakeDevice,
    unload_all: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(device_module, "STATUS_OVERDUE_AFTER", 0.3)
    purifier.ignore_registrations = 1_000
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    issue_id = f"no_status_{entry.entry_id}"
    issues = ir.async_get(hass)
    await set_up(hass, entry)
    await until(lambda: issues.async_get_issue(DOMAIN, issue_id) is not None)

    await hass.config_entries.async_unload(entry.entry_id)

    assert issues.async_get_issue(DOMAIN, issue_id) is None
