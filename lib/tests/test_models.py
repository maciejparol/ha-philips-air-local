"""Model profiles."""

from dataclasses import replace

import pytest

from aiophilipsair import DeviceKind, profile_for
from aiophilipsair.models import TIMER_HOURS


@pytest.mark.parametrize(
    ("model", "kind"),
    [
        ("AC4220/12", DeviceKind.PURIFIER),
        ("ac4220/10", DeviceKind.PURIFIER),
        ("AC4220", DeviceKind.PURIFIER),
        ("AC4221/11", DeviceKind.PURIFIER),
        ("AC0950/80", DeviceKind.PURIFIER),
        ("AC0951/13", DeviceKind.PURIFIER),
        ("AC2210/10", DeviceKind.PURIFIER),
        ("AC2220/10", DeviceKind.PURIFIER),
        ("AC2221/13", DeviceKind.PURIFIER),
        ("AC3220/10", DeviceKind.PURIFIER),
        ("HU5710/00", DeviceKind.HUMIDIFIER),
        ("HU1509/00", DeviceKind.HUMIDIFIER),
        ("HU1510/00", DeviceKind.HUMIDIFIER),
        ("HU4209/00", DeviceKind.HUMIDIFIER),
    ],
)
def test_known_models(model: str, kind: DeviceKind) -> None:
    profile = profile_for(model)

    assert profile is not None
    assert profile.kind is kind
    assert profile.modes["auto"] == 0


@pytest.mark.parametrize("model", [None, "", "AC9999/10"])
def test_unknown_models(model: str | None) -> None:
    assert profile_for(model) is None


@pytest.mark.parametrize(
    ("model", "verified"),
    [
        ("AC4220", True),
        ("HU5710", True),
        ("AC4221", False),
        ("HU1509", False),
        ("HU4209", False),
        ("AC0950", False),
        ("AC2210", False),
        ("AC3220", False),
    ],
)
def test_verified_models(model: str, verified: bool) -> None:
    profile = profile_for(model)

    assert profile is not None
    assert profile.verified is verified


def test_an_ac4221_is_an_ac4220_seen_by_others() -> None:
    ac4220, ac4221 = profile_for("AC4220"), profile_for("AC4221")

    assert ac4220 is not None
    assert ac4221 is not None
    assert replace(ac4221, verified=True) == ac4220


def test_target_humidity_mode() -> None:
    humidifier, purifier = profile_for("HU5710"), profile_for("AC4220")

    assert humidifier is not None
    assert humidifier.target_humidity_mode in humidifier.modes
    assert purifier is not None
    assert purifier.target_humidity_mode is None


def test_timer_hours() -> None:
    assert TIMER_HOURS[0] == 0
    assert TIMER_HOURS[1] == 2
    assert TIMER_HOURS[12] == 13


@pytest.mark.parametrize(
    ("model", "step", "speed"),
    [
        ("AC4220", 1, 1),
        ("AC4220", 4, 4),
        ("AC4220", 18, 5),  # speed 5 and turbo
        ("AC4220", 0, 0),
        ("AC4220", 7, None),
        ("AC4220", None, None),
        ("HU5710", 3, 3),
        ("HU5710", 18, None),
        ("HU4209", 3, 3),
        ("AC2210", 18, 5),  # speed 5 and turbo
        ("AC0950", 18, 3),  # turbo, its third and fastest
        ("AC0950", 3, None),
        ("HU1509", 1, None),  # which step each mode reports is not known
    ],
)
def test_fan_speed(model: str, step: int | None, speed: int | None) -> None:
    profile = profile_for(model)

    assert profile is not None
    assert profile.fan_speed(step) == speed
