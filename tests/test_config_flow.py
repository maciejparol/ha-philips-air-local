"""Adding a device, changing its address and its options."""

from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_MAC
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from custom_components.philips_air_local.const import CONF_REQUEST_STATUS, DOMAIN
from lib.tests.fake_device import FakeDevice

from .conftest import (
    HUMIDIFIER_HOST,
    PURIFIER_HOST,
    PURIFIER_ID,
    entry_for,
    set_up,
)

DHCP = DhcpServiceInfo(ip=PURIFIER_HOST, hostname="purifier", macaddress="aabbccddeeff")


async def test_user_adds_a_device(
    hass: HomeAssistant, purifier: FakeDevice, unload_all: None
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: f" {PURIFIER_HOST} "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Test"
    assert result["data"] == {CONF_HOST: PURIFIER_HOST}
    assert result["result"].unique_id == PURIFIER_ID
    await hass.async_block_till_done()


async def test_user_retries_after_no_answer(
    hass: HomeAssistant, purifier: FakeDevice, unload_all: None
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.99"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: PURIFIER_HOST}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_a_device_moved_to_a_new_address_is_updated(
    hass: HomeAssistant, purifier: FakeDevice, network: dict[str, FakeDevice]
) -> None:
    entry = entry_for("192.0.2.50", PURIFIER_ID)
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: PURIFIER_HOST}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == PURIFIER_HOST


async def test_dhcp_discovery_asks_to_confirm(
    hass: HomeAssistant, purifier: FakeDevice, unload_all: None
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DHCP
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "confirm"
    assert result["description_placeholders"] == {
        "name": "Test",
        "model": "AC4220/12",
        "host": PURIFIER_HOST,
    }

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: PURIFIER_HOST, CONF_MAC: "aa:bb:cc:dd:ee:ff"}
    await hass.async_block_till_done()


async def test_dhcp_discovery_follows_a_device_to_a_new_address(
    hass: HomeAssistant, purifier: FakeDevice
) -> None:
    entry = entry_for("192.0.2.50", PURIFIER_ID)
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DHCP
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == PURIFIER_HOST
    # Added by its address, it learns its MAC address from the network.
    assert entry.data[CONF_MAC] == "aa:bb:cc:dd:ee:ff"


async def test_dhcp_discovery_of_something_else_aborts(
    hass: HomeAssistant, network: dict[str, FakeDevice]
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DHCP
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_philips_air"


async def test_reconfigure_changes_the_address(
    hass: HomeAssistant,
    purifier: FakeDevice,
    network: dict[str, FakeDevice],
    unload_all: None,
) -> None:
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID, **{CONF_REQUEST_STATUS: False})
    await set_up(hass, entry)
    network["192.0.2.55"] = purifier

    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.99"}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.55"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "192.0.2.55"
    await hass.async_block_till_done()


async def test_reconfigure_refuses_another_device(
    hass: HomeAssistant, purifier: FakeDevice, humidifier: FakeDevice, unload_all: None
) -> None:
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID, **{CONF_REQUEST_STATUS: False})
    await set_up(hass, entry)

    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HUMIDIFIER_HOST}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "other_device"
    assert entry.data[CONF_HOST] == PURIFIER_HOST


async def test_options_switch_off_asking_for_status(
    hass: HomeAssistant, purifier: FakeDevice, unload_all: None
) -> None:
    entry = entry_for(PURIFIER_HOST, PURIFIER_ID)
    await set_up(hass, entry)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_REQUEST_STATUS: False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {CONF_REQUEST_STATUS: False}
