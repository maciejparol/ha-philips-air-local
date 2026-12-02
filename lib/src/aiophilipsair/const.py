"""Keys of the status the Air+ generation reports.

Names are what each key was seen to do on a real device. A key not listed
here is still kept in the raw status, so it can be read and studied.
"""

from enum import StrEnum
from typing import Final

DEFAULT_PORT: Final = 5683


class Key(StrEnum):
    """Status keys, by what they mean."""

    # Identity
    NAME = "D01S03"
    CODENAME = "D01S04"
    MODEL = "D01S05"
    SERIAL_NUMBER = "D01S0D"
    FIRMWARE = "D01S12"
    WIFI_VERSION = "WifiVersion"
    DEVICE_ID = "DeviceId"
    PRODUCT_ID = "ProductId"

    # Connection and housekeeping
    RSSI = "rssi"
    FREE_MEMORY = "free_memory"
    UPTIME_MS = "Runtime"
    STATUS_TYPE = "StatusType"
    CONNECT_TYPE = "ConnectType"
    OTA_CHECK = "otacheck"

    # Settings
    POWER = "D03102"
    CHILD_LOCK = "D03103"
    DISPLAY_BACKLIGHT = "D03105"
    FUNCTION = "D0310A"
    MODE = "D0310C"
    FAN_STEP = "D0310D"
    TIMER = "D03110"
    TARGET_HUMIDITY = "D03128"
    PREFERRED_INDEX = "D0312A"
    BEEP = "D03130"
    STANDBY_SENSORS = "D03134"
    LAMP_MODE = "D03135"
    AMBIENT_LIGHT_MODE = "D03137"
    AUTO_QUICKDRY = "D03138"
    QUICKDRY = "D03139"
    AUTO_PLUS = "D03180"

    # Measurements
    ALLERGEN_INDEX = "D03120"
    GAS_LEVEL = "D03122"
    HUMIDITY = "D03125"
    TIMER_REMAINING = "D03211"
    PM25 = "D03221"
    TEMPERATURE_TENTHS = "D03224"
    ERROR_CODE = "D03240"

    # Filters: hours left until cleaning (on a purifier: of its pre-filter)
    # and until replacement, and the hours each lasts. A humidifier's one
    # filter has both counters.
    CLEANING_HOURS_LEFT = "D0520D"
    CLEANING_HOURS_TOTAL = "D05207"
    REPLACEMENT_HOURS_LEFT = "D0540E"
    REPLACEMENT_HOURS_TOTAL = "D05408"
