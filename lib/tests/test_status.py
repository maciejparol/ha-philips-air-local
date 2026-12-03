"""Reading a status."""

from datetime import timedelta

import pytest

from aiophilipsair import (
    AirQuality,
    DeviceInfo,
    DeviceStatus,
    ErrorFlag,
    FilterCounter,
    FilterStatus,
)

from .helpers import load_status


def test_purifier_status() -> None:
    status = DeviceStatus(load_status("ac4220_12.json"))

    assert status.model == "AC4220/12"
    assert status.name == "Purifier"
    assert status.firmware == "0.2.3"
    assert status.wifi_version == "AWS_Philips_AIR_Combo@86"
    assert status.temperature == 24.4
    assert status.rssi == -40
    assert status.uptime == timedelta(milliseconds=402299462)
    assert status.error_code == 0
    assert status.errors == ErrorFlag(0)
    assert status.stopped_by_fault is False
    assert status.unknown_error_bits == []
    assert status.filters == {
        FilterCounter.CLEANING: FilterStatus(FilterCounter.CLEANING, 622, 720),
        FilterCounter.REPLACEMENT: FilterStatus(FilterCounter.REPLACEMENT, 5515, 9600),
    }
    assert repr(status) == "DeviceStatus('AC4220/12', 59 keys)"


def test_status_is_a_mapping_of_the_raw_keys() -> None:
    raw = load_status("ac4220_12.json")
    status = DeviceStatus(raw)

    assert dict(status) == raw
    assert len(status) == len(raw)
    assert status["D03R81"] == raw["D03R81"]


FAULT = ErrorFlag.FAULT_BIT_14 | ErrorFlag.FAULT_BIT_15


def test_empty_water_tank_and_the_bits_that_come_with_it() -> None:
    """The humidifier was recorded with its tank empty: error code -16128."""
    status = DeviceStatus(load_status("hu5710_00.json"))

    assert status.error_code == 0xC100
    assert status.errors == ErrorFlag.WATER_TANK_EMPTY | FAULT
    assert status.stopped_by_fault is True
    assert status.unknown_error_bits == []


@pytest.mark.parametrize(
    ("code", "errors", "stopped", "unknown"),
    [
        (-15360, ErrorFlag.NOT_ASSEMBLED | FAULT, True, []),  # cover off, as sent
        (0xC400, ErrorFlag.NOT_ASSEMBLED | FAULT, True, []),
        # An HU5710 that switched itself off without water, as sent while
        # the tank was filled: empty, lifted out, back in, switched on.
        (
            -14080,
            ErrorFlag.WATER_TANK_EMPTY | ErrorFlag.OFF_FOR_LACK_OF_WATER | FAULT,
            True,
            [],
        ),
        (
            -13312,
            ErrorFlag.NOT_ASSEMBLED | ErrorFlag.OFF_FOR_LACK_OF_WATER | FAULT,
            True,
            [],
        ),
        (-14336, ErrorFlag.OFF_FOR_LACK_OF_WATER | FAULT, True, []),
        # An AC4220 with its pre-filter's, then its filter's hours set to 0;
        # it kept running.
        (-16383, ErrorFlag.PURIFIER_CLEANING_DUE | FAULT, False, []),
        (-16380, ErrorFlag.PURIFIER_REPLACEMENT_DUE | FAULT, False, []),
        # An HU5710 with an empty tank, with its filter's cleaning, then
        # replacement hours set to 0.
        (
            -16096,
            ErrorFlag.HUMIDIFIER_CLEANING_DUE | ErrorFlag.WATER_TANK_EMPTY | FAULT,
            True,
            [],
        ),
        (
            -16000,
            ErrorFlag.HUMIDIFIER_REPLACEMENT_DUE | ErrorFlag.WATER_TANK_EMPTY | FAULT,
            True,
            [],
        ),
        (0x0002, ErrorFlag(0), False, [1]),
        (0x0000, ErrorFlag(0), False, []),
    ],
)
def test_error_bits(
    code: int, errors: ErrorFlag, stopped: bool, unknown: list[int]
) -> None:
    status = DeviceStatus({"D03240": code})

    assert status.errors == errors
    assert status.stopped_by_fault is stopped
    assert status.unknown_error_bits == unknown


@pytest.mark.parametrize(
    ("index", "quality"),
    [
        (0, None),
        (1, AirQuality.GOOD),
        (3, AirQuality.GOOD),
        (4, AirQuality.FAIR),
        (6, AirQuality.FAIR),
        (7, AirQuality.POOR),
        (9, AirQuality.POOR),
        (10, AirQuality.VERY_POOR),
        (12, AirQuality.VERY_POOR),
    ],
)
def test_air_quality(index: int, quality: AirQuality | None) -> None:
    assert DeviceStatus({"D03120": index}).air_quality is quality


def test_values_of_the_wrong_type_read_as_missing() -> None:
    status = DeviceStatus({"D03224": "warm", "D01S05": 4220, "rssi": True})

    assert status.temperature is None
    assert status.model is None
    assert status.rssi is None
    assert status.uptime is None
    assert status.error_code is None
    assert status.errors is None
    assert status.stopped_by_fault is None
    assert status.air_quality is None
    assert status.unknown_error_bits == []
    assert status.filters == {}


@pytest.mark.parametrize(
    ("left", "total", "percent", "attention"),
    [
        (720, 720, 100.0, False),
        (1, 1800, 100 / 1800, False),  # never rounds down to nothing
        (0, 360, 0.0, True),
        (-5, 360, 0.0, True),
        (10, 0, 0.0, False),
        (900, 720, 100.0, False),
    ],
)
def test_filter_life(left: int, total: int, percent: float, attention: bool) -> None:
    life = FilterStatus(FilterCounter.REPLACEMENT, left, total)

    assert life.percent_left == pytest.approx(percent)
    assert life.needs_attention is attention


def test_starting_a_countdown_over_sets_all_its_hours_left() -> None:
    cleaning = FilterStatus(FilterCounter.CLEANING, 12, 720)
    replacement = FilterStatus(FilterCounter.REPLACEMENT, 0, 9600)

    assert cleaning.reset_values == {"D0520D": 720}
    assert replacement.reset_values == {"D0540E": 9600}


def test_device_info() -> None:
    info = DeviceInfo.from_json(
        {
            "product_id": "p",
            "device_id": "d",
            "name": "Purifier ",
            "type": "Unicorn",
            "modelid": "AC4220/12",
            "swversion": "0.0.0",
        }
    )

    assert info == DeviceInfo("d", "p", "Purifier", "AC4220/12", "Unicorn")
    assert DeviceInfo.from_json({}) == DeviceInfo("", "", "", "", "")
