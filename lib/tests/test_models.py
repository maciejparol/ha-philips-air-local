"""Model profiles."""

import pytest

from aiophilipsair import DeviceKind, profile_for
from aiophilipsair.models import TIMER_HOURS


@pytest.mark.parametrize(
    ("model", "kind"),
    [
        ("AC4220/12", DeviceKind.PURIFIER),
        ("ac4220/10", DeviceKind.PURIFIER),
        ("AC4220", DeviceKind.PURIFIER),
        ("HU5710/00", DeviceKind.HUMIDIFIER),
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
    ],
)
def test_fan_speed(model: str, step: int | None, speed: int | None) -> None:
    profile = profile_for(model)

    assert profile is not None
    assert profile.fan_speed(step) == speed
