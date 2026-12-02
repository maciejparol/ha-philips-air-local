"""Constants of the Philips Air Local integration."""

from typing import Final

DOMAIN: Final = "philips_air_local"
MANUFACTURER: Final = "Philips"

# Option: ask a silent device for its status (it checks for firmware to do so).
CONF_REQUEST_STATUS: Final = "request_status"
DEFAULT_REQUEST_STATUS: Final = True
