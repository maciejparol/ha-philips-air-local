"""Asyncio client for Philips air purifiers and humidifiers on the local network.

The devices of the "Air+" generation speak CoAP over UDP port 5683. Their status
and commands are JSON, encrypted with a key that the client and the device
derive from a shared counter.
"""

from .exceptions import PhilipsAirError

__all__ = ["PhilipsAirError"]
