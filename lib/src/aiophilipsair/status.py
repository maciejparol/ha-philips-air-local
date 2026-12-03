"""What a device says about itself, read into typed values."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import timedelta
from enum import IntFlag, StrEnum
from typing import Any, Self

from .const import Key


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    """Identity of a device, from its unencrypted /sys/dev/info resource.

    The device answers it at once, unlike its status, so it identifies a
    device before any status has arrived and tells that the device is up.
    """

    device_id: str
    product_id: str
    name: str
    model: str
    codename: str

    @classmethod
    def from_json(cls, document: Mapping[str, Any]) -> Self:
        """Read the info resource; missing fields become empty strings."""
        return cls(
            device_id=str(document.get("device_id", "")),
            product_id=str(document.get("product_id", "")),
            name=str(document.get("name", "")).strip(),
            model=str(document.get("modelid", "")),
            codename=str(document.get("type", "")),
        )


class ErrorFlag(IntFlag):
    """Bits of the error code that are understood.

    Measured on an HU5710: an empty water tank set 0xC100 and a removed
    cover 0xC400; each went back to 0 once fixed, and the fan stood still
    while it lasted. Left without water long enough, it switched itself off
    and added bit 11 (0xC900). That bit stayed after the tank was filled
    (0xC800) and went only when the device was switched on again.

    A filter that falls due sets a bit of its own, which goes once its
    countdown is started over. A purifier and a humidifier use different
    bits: with its counters set to 0, an AC4220 sent 0xC001 for its
    pre-filter and 0xC004 for its filter, and kept running; an HU5710 with
    an empty tank sent 0xC120 for cleaning and 0xC180 for replacement.
    """

    PURIFIER_CLEANING_DUE = 1 << 0  # the pre-filter's
    PURIFIER_REPLACEMENT_DUE = 1 << 2
    HUMIDIFIER_CLEANING_DUE = 1 << 5
    HUMIDIFIER_REPLACEMENT_DUE = 1 << 7
    WATER_TANK_EMPTY = 1 << 8
    NOT_ASSEMBLED = 1 << 10  # the Air+ app: "not fully assembled"
    # The Air+ app: "turned off to save energy because of lack of water".
    OFF_FOR_LACK_OF_WATER = 1 << 11
    # Bits 14 and 15 came and went together with every fault seen so far,
    # a filter falling due included; what each says on its own is not known.
    FAULT_BIT_14 = 1 << 14
    FAULT_BIT_15 = 1 << 15


# The faults a device was seen to stop for. A filter falling due is not
# among them: a purifier keeps running, and whether a humidifier stops is
# not known, as it was seen only with its tank empty.
_STOPPING_FAULTS = (
    ErrorFlag.WATER_TANK_EMPTY
    | ErrorFlag.NOT_ASSEMBLED
    | ErrorFlag.OFF_FOR_LACK_OF_WATER
)


class AirQuality(StrEnum):
    """Philips' scale for the allergen index, which the light ring shows."""

    GOOD = "good"  # 1-3
    FAIR = "fair"  # 4-6
    POOR = "poor"  # 7-9
    VERY_POOR = "very_poor"  # 10-12


class FilterCounter(StrEnum):
    """What a device counts the hours down to.

    A purifier counts down to cleaning its pre-filter and to replacing its
    filter; a humidifier counts down to cleaning and to replacing its one
    filter. The Air+ app shows the same two counters.
    """

    CLEANING = "cleaning"
    REPLACEMENT = "replacement"


_FILTER_KEYS = {
    FilterCounter.CLEANING: (Key.CLEANING_HOURS_LEFT, Key.CLEANING_HOURS_TOTAL),
    FilterCounter.REPLACEMENT: (
        Key.REPLACEMENT_HOURS_LEFT,
        Key.REPLACEMENT_HOURS_TOTAL,
    ),
}
_ERROR_CODE_BITS = 16
_KNOWN_ERRORS = sum(flag.value for flag in ErrorFlag)


@dataclass(frozen=True, slots=True)
class FilterStatus:
    """How long until a filter is due for cleaning or replacement."""

    counter: FilterCounter
    hours_left: int
    hours_total: int

    @property
    def percent_left(self) -> float:
        """Percent left until due, 0 only when no hour is left at all."""
        if self.hours_total <= 0 or self.hours_left <= 0:
            return 0.0
        return min(100.0, 100.0 * self.hours_left / self.hours_total)

    @property
    def needs_attention(self) -> bool:
        """Tell whether the cleaning or replacement is due."""
        return self.hours_left <= 0

    @property
    def reset_values(self) -> dict[str, int]:
        """The setting that starts this countdown over, all its hours left.

        A device takes any number of hours left, so a countdown started over
        by mistake can be set back to what it was. On an HU5710 set the
        replacement back first: any hours left given for replacement start
        its cleaning countdown over too.
        """
        return {_FILTER_KEYS[self.counter][0]: self.hours_total}


class DeviceStatus(Mapping[str, Any]):
    """The status of a device: the raw keys, plus typed readings of known ones.

    It is a read-only mapping of the raw status, so a key no property reads
    yet is still there to look at.
    """

    __slots__ = ("_raw",)

    def __init__(self, raw: Mapping[str, Any]) -> None:
        """Wrap a raw status as the device sent it."""
        self._raw = dict(raw)

    def __getitem__(self, key: str) -> Any:
        """Return a raw value."""
        return self._raw[key]

    def __iter__(self) -> Iterator[str]:
        """Iterate over the raw keys."""
        return iter(self._raw)

    def __len__(self) -> int:
        """Count the raw keys."""
        return len(self._raw)

    def __repr__(self) -> str:
        """Show the model and how many keys the status has."""
        return f"DeviceStatus({self.model!r}, {len(self._raw)} keys)"

    def int_value(self, key: str) -> int | None:
        """Return an integer value, or None when absent or not an integer."""
        value = self._raw.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        return value

    def str_value(self, key: str) -> str | None:
        """Return a text value, or None when absent or not text."""
        value = self._raw.get(key)
        return value if isinstance(value, str) else None

    # Identity

    @property
    def name(self) -> str | None:
        """The name given to the device in the official app."""
        value = self.str_value(Key.NAME)
        return value.strip() if value is not None else None

    @property
    def model(self) -> str | None:
        """The model with its suffix, for example AC4220/12."""
        return self.str_value(Key.MODEL)

    @property
    def firmware(self) -> str | None:
        """The firmware version."""
        return self.str_value(Key.FIRMWARE)

    @property
    def wifi_version(self) -> str | None:
        """The Wi-Fi module's firmware, for example AWS_Philips_AIR_Combo@86."""
        return self.str_value(Key.WIFI_VERSION)

    # Housekeeping

    @property
    def rssi(self) -> int | None:
        """Wi-Fi signal strength in dBm."""
        return self.int_value(Key.RSSI)

    @property
    def uptime(self) -> timedelta | None:
        """Time since the device last started."""
        milliseconds = self.int_value(Key.UPTIME_MS)
        return None if milliseconds is None else timedelta(milliseconds=milliseconds)

    # Measurements

    @property
    def temperature(self) -> float | None:
        """Temperature in °C."""
        tenths = self.int_value(Key.TEMPERATURE_TENTHS)
        return None if tenths is None else tenths / 10

    @property
    def error_code(self) -> int | None:
        """The raw error code, as an unsigned 16-bit number."""
        value = self.int_value(Key.ERROR_CODE)
        return None if value is None else value & ((1 << _ERROR_CODE_BITS) - 1)

    @property
    def errors(self) -> ErrorFlag | None:
        """The understood bits of the error code that are set."""
        code = self.error_code
        return None if code is None else ErrorFlag(code & _KNOWN_ERRORS)

    @property
    def air_quality(self) -> AirQuality | None:
        """The allergen index on Philips' four-step scale."""
        index = self.int_value(Key.ALLERGEN_INDEX)
        if index is None or index < 1:
            return None
        if index <= 3:  # noqa: PLR2004 - the scale's steps
            return AirQuality.GOOD
        if index <= 6:  # noqa: PLR2004
            return AirQuality.FAIR
        if index <= 9:  # noqa: PLR2004
            return AirQuality.POOR
        return AirQuality.VERY_POOR

    @property
    def stopped_by_fault(self) -> bool | None:
        """Whether an understood fault keeps the device from working."""
        errors = self.errors
        return None if errors is None else bool(errors & _STOPPING_FAULTS)

    @property
    def unknown_error_bits(self) -> list[int]:
        """Numbers of the error code's set bits that are not understood yet."""
        unknown = (self.error_code or 0) & ~_KNOWN_ERRORS
        return [bit for bit in range(_ERROR_CODE_BITS) if unknown & (1 << bit)]

    @property
    def filters(self) -> dict[FilterCounter, FilterStatus]:
        """The filter counters this device reports."""
        result: dict[FilterCounter, FilterStatus] = {}
        for counter, (left_key, total_key) in _FILTER_KEYS.items():
            left, total = self.int_value(left_key), self.int_value(total_key)
            if left is not None and total is not None:
                result[counter] = FilterStatus(counter, left, total)
        return result
