"""Fixtures for the library's tests."""

from collections.abc import AsyncIterator

import pytest

from .fake_device import FakeDevice
from .helpers import load_status


@pytest.fixture(autouse=True)
def _sockets(socket_enabled: None) -> None:
    """The tests talk UDP to a fake device on localhost."""


@pytest.fixture
async def purifier() -> AsyncIterator[FakeDevice]:
    device = await FakeDevice.start(load_status("ac4220_12.json"))
    yield device
    device.close()


@pytest.fixture
async def humidifier() -> AsyncIterator[FakeDevice]:
    device = await FakeDevice.start(
        load_status("hu5710_00.json"),
        info={
            "product_id": "1" * 32,
            "device_id": "e" * 32,
            "name": "Humidifier",
            "type": "Stargazer",
            "modelid": "HU5710/00",
            "swversion": "0.0.0",
            "option": "119",
        },
    )
    yield device
    device.close()
