"""Asyncio client for Philips air purifiers and humidifiers on the local network.

The devices of the "Air+" generation speak CoAP over UDP port 5683. Their status
and commands are JSON, encrypted with a key that the client and the device
derive from a shared counter.
"""

from .client import ControlValue, PhilipsAirClient
from .const import DEFAULT_PORT, Key
from .device import PhilipsAirDevice
from .exceptions import (
    CannotConnectError,
    CommandRejectedError,
    DecryptionError,
    PhilipsAirError,
    ProtocolError,
)
from .models import DeviceKind, ModelProfile, profile_for
from .status import (
    AirQuality,
    DeviceInfo,
    DeviceStatus,
    ErrorFlag,
    FilterCounter,
    FilterStatus,
)

__all__ = [
    "DEFAULT_PORT",
    "AirQuality",
    "CannotConnectError",
    "CommandRejectedError",
    "ControlValue",
    "DecryptionError",
    "DeviceInfo",
    "DeviceKind",
    "DeviceStatus",
    "ErrorFlag",
    "FilterCounter",
    "FilterStatus",
    "Key",
    "ModelProfile",
    "PhilipsAirClient",
    "PhilipsAirDevice",
    "PhilipsAirError",
    "ProtocolError",
    "profile_for",
]
