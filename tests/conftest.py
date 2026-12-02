"""Fixtures shared by the integration's tests.

The integration talks to fake devices on localhost (the library's own fake),
reached under made-up addresses.
"""

from collections.abc import AsyncIterator, Iterator
import socket

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from aiophilipsair import PhilipsAirClient, PhilipsAirDevice, device as device_module
from custom_components import philips_air_local as integration
from custom_components.philips_air_local import config_flow
from custom_components.philips_air_local.const import DOMAIN
from lib.tests.fake_device import FakeDevice
from lib.tests.helpers import load_status, until

PURIFIER_HOST = "192.0.2.5"
HUMIDIFIER_HOST = "192.0.2.6"
PURIFIER_ID = "f" * 32
HUMIDIFIER_ID = "e" * 32


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant load the integration from custom_components."""


@pytest.fixture(autouse=True)
def _sockets(socket_enabled: None) -> None:
    """The tests talk UDP to fake devices on localhost."""


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten the library's waits from minutes to fractions of a second."""
    monkeypatch.setattr(device_module, "HEARTBEAT_INTERVAL", 0.2)
    monkeypatch.setattr(device_module, "EAGER_RENEWAL_INTERVAL", 0.2)
    monkeypatch.setattr(device_module, "STATUS_REQUEST_DELAYS", (0.1, 0.3))
    monkeypatch.setattr(device_module, "RECONNECT_DELAYS", (0.05, 0.1))


def _closed_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def network(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, FakeDevice]]:
    """Addresses of fake devices; any other address does not answer."""
    hosts: dict[str, FakeDevice] = {}
    nobody = _closed_port()

    def client(host: str, *_: object, **__: object) -> PhilipsAirClient:
        fake = hosts.get(host)
        port = fake.port if fake is not None else nobody
        return PhilipsAirClient("127.0.0.1", port, timeout=0.1, attempts=1)

    def device(host: str, *, request_status: bool = True) -> PhilipsAirDevice:
        return PhilipsAirDevice(
            host, request_status=request_status, client=client(host)
        )

    monkeypatch.setattr(integration, "PhilipsAirDevice", device)
    monkeypatch.setattr(config_flow, "PhilipsAirClient", client)
    yield hosts
    for fake in hosts.values():
        fake.close()


@pytest.fixture
async def purifier(network: dict[str, FakeDevice]) -> FakeDevice:
    """An AC4220 at PURIFIER_HOST."""
    fake = await FakeDevice.start(load_status("ac4220_12.json"))
    network[PURIFIER_HOST] = fake
    return fake


@pytest.fixture
async def humidifier(network: dict[str, FakeDevice]) -> FakeDevice:
    """An HU5710 at HUMIDIFIER_HOST, with its water tank empty."""
    fake = await FakeDevice.start(
        load_status("hu5710_00.json"),
        info={
            "product_id": "1" * 32,
            "device_id": HUMIDIFIER_ID,
            "name": "Humidifier",
            "type": "Stargazer",
            "modelid": "HU5710/00",
            "swversion": "0.0.0",
            "option": "119",
        },
    )
    network[HUMIDIFIER_HOST] = fake
    return fake


def entry_for(host: str, unique_id: str, **options: object) -> MockConfigEntry:
    """A config entry of the device at ``host``."""
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=unique_id,
        title="Device",
        data={CONF_HOST: host},
        options=options,
    )


@pytest.fixture
async def unload_all(hass: HomeAssistant) -> AsyncIterator[None]:
    """Unload every entry at the end, so no device is left watched."""
    yield
    for entry in hass.config_entries.async_entries(DOMAIN):
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def set_up(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add the entry and wait until it is set up."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture
async def purifier_entry(
    hass: HomeAssistant, purifier: FakeDevice, unload_all: None
) -> FakeDevice:
    """The purifier, set up, with its first status shown."""
    await set_up(hass, entry_for(PURIFIER_HOST, PURIFIER_ID))
    await until(lambda: hass.states.get("fan.test") is not None)
    return purifier


@pytest.fixture
async def humidifier_entry(
    hass: HomeAssistant, humidifier: FakeDevice, unload_all: None
) -> FakeDevice:
    """The humidifier, set up, with its first status shown."""
    await set_up(hass, entry_for(HUMIDIFIER_HOST, HUMIDIFIER_ID))
    await until(lambda: hass.states.get("humidifier.humidifier") is not None)
    return humidifier
