"""A device kept up to date in the background."""

import asyncio

import pytest

from aiophilipsair import (
    CannotConnectError,
    DeviceKind,
    FilterCounter,
    PhilipsAirClient,
    PhilipsAirDevice,
    PhilipsAirError,
    device as device_module,
)
from aiophilipsair.coap import Option

from .fake_device import FakeDevice
from .helpers import until


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(device_module, "HEARTBEAT_INTERVAL", 0.2)
    monkeypatch.setattr(device_module, "EAGER_RENEWAL_INTERVAL", 0.2)
    monkeypatch.setattr(device_module, "STATUS_REQUEST_DELAYS", (0.1, 0.3))
    monkeypatch.setattr(device_module, "RECONNECT_DELAYS", (0.05, 0.1))


def watched(fake: FakeDevice, *, request_status: bool = True) -> PhilipsAirDevice:
    client = PhilipsAirClient("127.0.0.1", fake.port, timeout=0.1, attempts=1)
    return PhilipsAirDevice("127.0.0.1", request_status=request_status, client=client)


async def test_start_identifies_and_asks_for_the_status(purifier: FakeDevice) -> None:
    device = watched(purifier)
    calls: list[None] = []
    device.add_listener(lambda: calls.append(None))

    info = await device.async_start()
    assert info.model == "AC4220/12"
    assert device.available
    assert device.status is None
    assert device.profile is not None  # known from the info alone
    assert device.profile.kind is DeviceKind.PURIFIER

    await until(lambda: device.status is not None)
    await device.async_stop()

    assert purifier.commands == [{}]  # asked once, then the status came
    assert calls


async def test_changes_reach_the_listeners(humidifier: FakeDevice) -> None:
    device = watched(humidifier, request_status=False)
    await device.async_start()
    await until(lambda: humidifier.observers)

    humidifier.change(D03125=45)
    await until(lambda: device.status is not None)
    assert device.status is not None
    assert device.status.int_value("D03125") == 45
    assert device.profile is not None
    assert device.profile.kind is DeviceKind.HUMIDIFIER

    await device.async_set({"D03128": 55})
    await until(
        lambda: device.status is not None and device.status.int_value("D03128") == 55
    )
    await device.async_request_status()
    await device.async_stop()

    assert humidifier.commands == [{"D03128": 55}, {}]


async def test_a_silent_device_is_asked_a_few_times_then_left_alone(
    humidifier: FakeDevice,
) -> None:
    pushes: list[None] = []
    original = humidifier.push
    humidifier.push = lambda **_: pushes.append(None)  # type: ignore[method-assign]

    device = watched(humidifier)
    await device.async_start()
    await asyncio.sleep(1.0)
    await device.async_stop()

    humidifier.push = original  # type: ignore[method-assign]
    assert len(humidifier.commands) == 2  # one per delay
    assert device.status is None
    assert device.available


def registrations(fake: FakeDevice) -> int:
    return sum(
        message.option(Option.OBSERVE) == b"" for message in fake.received
    )  # Observe 0 is encoded empty


async def test_an_ignored_observer_registers_again_soon(
    purifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(device_module, "HEARTBEAT_INTERVAL", 30.0)
    monkeypatch.setattr(device_module, "EAGER_RENEWAL_INTERVAL", 0.05)
    purifier.ignore_registrations = 2
    device = watched(purifier, request_status=False)
    await device.async_start()

    await until(lambda: purifier.observers)
    purifier.change(D03221=9)
    await until(lambda: device.status is not None)
    renewed = registrations(purifier)
    await asyncio.sleep(0.3)
    await device.async_stop()

    assert renewed >= 3
    # With the status in, the renewals slow down to the heartbeat's.
    assert registrations(purifier) <= renewed + 1


async def test_renewing_eagerly_ends_after_a_while(
    humidifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(device_module, "HEARTBEAT_INTERVAL", 30.0)
    monkeypatch.setattr(device_module, "EAGER_RENEWAL_INTERVAL", 0.05)
    monkeypatch.setattr(device_module, "EAGER_RENEWAL_PERIOD", 0.2)
    device = watched(humidifier, request_status=False)
    await device.async_start()
    await asyncio.sleep(0.4)
    renewed = registrations(humidifier)
    await asyncio.sleep(0.3)
    await device.async_stop()

    assert device.status is None  # a humidifier standing still says nothing
    assert 2 <= renewed == registrations(humidifier)


@pytest.mark.parametrize(
    ("counter", "sent"),
    [
        (FilterCounter.CLEANING, {"D0520D": 360}),
        (FilterCounter.REPLACEMENT, {"D0540E": 1800}),
    ],
)
async def test_a_filter_countdown_starts_over(
    humidifier: FakeDevice, counter: FilterCounter, sent: dict[str, int]
) -> None:
    device = watched(humidifier, request_status=False)
    await device.async_start()
    await until(lambda: humidifier.observers)
    humidifier.change(D0520D=0, D0540E=12)
    await until(lambda: device.status is not None)

    await device.async_reset_filter(counter)
    await until(
        lambda: (
            device.status is not None and device.status.filters[counter].hours_left > 12
        )
    )
    await device.async_stop()

    assert humidifier.commands == [sent]
    assert device.status is not None
    assert not device.status.filters[counter].needs_attention


async def test_a_countdown_not_reported_cannot_start_over(purifier: FakeDevice) -> None:
    device = watched(purifier, request_status=False)
    await device.async_start()
    with pytest.raises(PhilipsAirError, match="cleaning"):
        await device.async_reset_filter(FilterCounter.CLEANING)
    await device.async_stop()

    assert purifier.commands == []


async def test_a_status_kept_from_us_is_told_until_it_comes(
    purifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(device_module, "STATUS_OVERDUE_AFTER", 0.3)
    purifier.ignore_registrations = 1_000  # every place taken by others
    device = watched(purifier)
    told: list[bool] = []
    device.add_listener(lambda: told.append(device.status_overdue))
    await device.async_start()

    await until(lambda: device.status_overdue)
    assert device.available
    assert device.status is None
    assert purifier.commands  # it was asked

    purifier.ignore_registrations = 0  # a place freed itself
    await until(lambda: purifier.observers)
    purifier.change(D03221=9)
    await until(lambda: device.status is not None)
    await device.async_stop()

    assert not device.status_overdue
    assert told[-2:] == [True, False]


async def test_a_device_that_falls_silent_is_asked_again(
    purifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(device_module, "SILENCE_LIMIT", 0.5)
    device = watched(purifier)
    told: list[bool] = []
    device.add_listener(lambda: told.append(device.status_overdue))
    await device.async_start()
    await until(lambda: device.status is not None)
    asked = len(purifier.commands)

    # Nothing changes: once silent for long, it is asked, and answers.
    purifier.status["D03221"] = 7
    await until(
        lambda: device.status is not None and device.status.int_value("D03221") == 7,
        seconds=3,
    )
    await device.async_stop()

    assert len(purifier.commands) > asked
    assert purifier.commands[asked:][0] == {}  # otacheck, popped by the fake
    assert True not in told


async def test_a_device_that_stays_silent_though_asked_is_told(
    purifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(device_module, "SILENCE_LIMIT", 0.4)
    monkeypatch.setattr(device_module, "STATUS_OVERDUE_AFTER", 0.4)
    device = watched(purifier)
    await device.async_start()
    await until(lambda: device.status is not None)

    # It stops pushing to anyone, as an AC4220 once did for 83 minutes.
    purifier.ignore_registrations = 1_000
    purifier.observers.clear()
    await until(lambda: device.status_overdue, seconds=3)
    assert device.available
    assert device.status is not None  # the last one, no longer known to be true

    purifier.ignore_registrations = 0
    await until(lambda: purifier.observers)
    purifier.change(D03221=9)
    await until(lambda: not device.status_overdue)
    await device.async_stop()

    assert device.status is not None
    assert device.status.int_value("D03221") == 9


async def test_a_device_not_asked_may_fall_silent(
    purifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(device_module, "SILENCE_LIMIT", 0.2)
    monkeypatch.setattr(device_module, "STATUS_OVERDUE_AFTER", 0.2)
    device = watched(purifier, request_status=False)
    await device.async_start()
    await until(lambda: purifier.observers)
    purifier.change(D03221=9)
    await until(lambda: device.status is not None)

    await asyncio.sleep(1.0)
    await device.async_stop()

    assert purifier.commands == []
    assert not device.status_overdue


async def test_a_device_not_asked_may_stay_silent(
    humidifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(device_module, "STATUS_OVERDUE_AFTER", 0.1)
    device = watched(humidifier, request_status=False)
    await device.async_start()
    await asyncio.sleep(0.5)
    await device.async_stop()

    assert device.status is None
    assert not device.status_overdue


async def test_unreachable_device_becomes_unavailable_and_comes_back(
    purifier: FakeDevice,
) -> None:
    device = watched(purifier, request_status=False)
    seen: list[bool] = []
    device.add_listener(lambda: seen.append(device.available))
    await device.async_start()

    purifier.silent = True
    await until(lambda: not device.available)

    purifier.silent = False
    purifier.restart()  # it rebooted meanwhile and forgot its observers
    await until(lambda: device.available)
    await until(lambda: purifier.observers)
    purifier.change(D03221=9)
    await until(lambda: device.status is not None)
    await device.async_stop()

    assert seen[:3] == [True, False, True]


async def test_start_fails_when_the_device_does_not_answer(
    purifier: FakeDevice,
) -> None:
    purifier.silent = True
    device = watched(purifier)

    with pytest.raises(CannotConnectError):
        await device.async_start()
    assert not device.available


async def test_a_failing_listener_does_not_stop_the_others(
    purifier: FakeDevice,
) -> None:
    device = watched(purifier, request_status=False)
    calls: list[str] = []

    def broken() -> None:
        raise RuntimeError

    device.add_listener(broken)
    remove = device.add_listener(lambda: calls.append("second"))
    await device.async_start()
    await until(lambda: purifier.observers)
    purifier.change(D03221=4)
    await until(lambda: calls)
    remove()
    remove()  # removing twice is harmless
    await device.async_stop()

    assert calls


async def test_profile_is_none_for_a_model_not_described(purifier: FakeDevice) -> None:
    purifier.info["modelid"] = "AC9999/10"
    device = watched(purifier, request_status=False)
    await device.async_start()
    await device.async_stop()

    assert device.profile is None
