"""The protocol client against a fake device."""

import asyncio
import json

import pytest

from aiophilipsair import (
    CannotConnectError,
    CommandRejectedError,
    DeviceInfo,
    DeviceStatus,
    PhilipsAirClient,
    ProtocolError,
)
from aiophilipsair.client import decode_status
from aiophilipsair.coap import Code, Message, MessageType, Option

from .fake_device import FakeDevice
from .helpers import until

type Addr = tuple[str, int]


def client(device: FakeDevice) -> PhilipsAirClient:
    return PhilipsAirClient("127.0.0.1", device.port, timeout=0.3, attempts=2)


async def test_info_identifies_the_device(purifier: FakeDevice) -> None:
    async with client(purifier) as philips:
        info = await philips.async_get_info()

    assert info == DeviceInfo("f" * 32, "0" * 32, "Test", "AC4220/12", "Unicorn")


async def test_info_without_a_device_id_is_refused(purifier: FakeDevice) -> None:
    purifier.info = {"modelid": "AC4220/12"}

    async with client(purifier) as philips:
        with pytest.raises(ProtocolError, match="device id"):
            await philips.async_get_info()


@pytest.mark.parametrize("payload", [b"not json", b"[1, 2]"])
async def test_unreadable_info_is_refused(purifier: FakeDevice, payload: bytes) -> None:
    async with client(purifier) as philips:
        endpoint = await philips._open()
        original = purifier._reply

        def reply(addr: Addr, request: Message, _: bytes) -> None:
            original(addr, request, payload)

        purifier._reply = reply  # type: ignore[method-assign,assignment]
        with pytest.raises(ProtocolError):
            await philips.async_get_info()
        assert endpoint.is_open


async def test_silent_device_cannot_be_reached(purifier: FakeDevice) -> None:
    purifier.silent = True

    async with client(purifier) as philips:
        with pytest.raises(CannotConnectError, match="No answer"):
            await philips.async_get_info()

    assert len(purifier.received) == 2  # one per attempt


async def test_status_comes_when_asked_for(purifier: FakeDevice) -> None:
    async with client(purifier) as philips:
        status = await philips.async_get_status(wait=2)

    assert status.model == "AC4220/12"
    assert purifier.commands == [{}]  # the firmware check, minus its own key


async def test_without_asking_a_quiet_device_stays_silent(purifier: FakeDevice) -> None:
    async with client(purifier) as philips:
        with pytest.raises(CannotConnectError, match="No status"):
            await philips.async_get_status(wait=0.3, request_push=False)


async def test_observation_brings_every_change(purifier: FakeDevice) -> None:
    statuses: list[DeviceStatus] = []
    async with client(purifier) as philips:
        await philips.async_observe(statuses.append)
        await until(lambda: purifier.observers)
        purifier.change(D03221=12)
        purifier.change(D03221=15)
        await until(lambda: len(statuses) == 2)

        # Renewing keeps one observer: the same socket and token.
        await philips.async_observe(statuses.append)
        await asyncio.sleep(0.05)
        assert len(purifier.observers) == 1

        # A status fetched meanwhile does not steal the observation.
        purifier.push()
        await philips.async_get_status(wait=2)
        purifier.change(D03221=20)
        await until(lambda: statuses[-1].int_value("D03221") == 20)

    assert [s.int_value("D03221") for s in statuses[:2]] == [12, 15]


async def test_stopping_deregisters_at_the_device(purifier: FakeDevice) -> None:
    statuses: list[DeviceStatus] = []
    async with client(purifier) as philips:
        await philips.async_observe(statuses.append)
        await until(lambda: purifier.observers)
        ((_, token),) = purifier.observers
        philips.stop_observing()
        await until(lambda: not purifier.observers)
        purifier.change(D03221=12)
        await asyncio.sleep(0.05)

    assert statuses == []
    cancel = purifier.received[-1]
    assert (cancel.code, cancel.token, cancel.uint_option(Option.OBSERVE)) == (
        Code.GET,
        token,
        1,
    )


async def test_closing_deregisters_too(purifier: FakeDevice) -> None:
    async with client(purifier) as philips:
        await philips.async_observe(lambda _: None)
        await until(lambda: purifier.observers)
    await until(lambda: not purifier.observers)


async def test_a_notification_nobody_observes_is_rejected(
    purifier: FakeDevice,
) -> None:
    statuses: list[DeviceStatus] = []
    async with client(purifier) as philips:
        await philips.async_observe(statuses.append)
        await until(lambda: purifier.observers)
        # The cancellation is lost, as a datagram can be.
        purifier.silent = True
        philips.stop_observing()
        await asyncio.sleep(0.05)
        purifier.silent = False
        purifier.change(D03221=12)
        await until(lambda: purifier.resets)

    assert statuses == []
    assert purifier.observers == {}


async def test_unreadable_notifications_are_ignored(purifier: FakeDevice) -> None:
    statuses: list[DeviceStatus] = []
    async with client(purifier) as philips:
        await philips.async_observe(statuses.append)
        await until(lambda: purifier.observers)
        ((addr, token),) = purifier.observers
        # Without an Observe number, so that they cannot pass for newer ones.
        for payload in (b"garbage", b""):
            purifier._send(
                addr, Message(MessageType.NON, Code.CONTENT, 7, token, (), payload)
            )
        purifier._send(addr, Message(MessageType.NON, Code.CHANGED, 8, token))
        purifier.change(D03221=3)
        await until(lambda: statuses)

    assert [s.int_value("D03221") for s in statuses] == [3]


async def test_command_changes_the_device(purifier: FakeDevice) -> None:
    statuses: list[DeviceStatus] = []
    async with client(purifier) as philips:
        await philips.async_observe(statuses.append)
        await philips.async_set({"D0310C": 17})
        await philips.async_set({"D03103": 1})
        await until(lambda: len(statuses) == 2)

    assert purifier.commands == [{"D0310C": 17}, {"D03103": 1}]
    assert statuses[-1]["StatusType"] == "control"


async def test_commands_go_one_at_a_time(
    purifier: FakeDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    in_flight = most = 0
    async with client(purifier) as philips:
        request = philips._request

        async def counted(code: Code, path: str, *, payload: bytes = b"") -> Message:
            nonlocal in_flight, most
            in_flight += 1
            most = max(most, in_flight)
            try:
                await asyncio.sleep(0.01)
                return await request(code, path, payload=payload)
            finally:
                in_flight -= 1

        monkeypatch.setattr(philips, "_request", counted)
        await asyncio.gather(
            philips.async_set({"D03103": 1}),
            philips.async_set({"D03130": 0}),
            philips.async_set({"D03103": 0}),
        )

    assert most == 1
    assert purifier.commands == [{"D03103": 1}, {"D03130": 0}, {"D03103": 0}]


async def test_command_after_the_device_restarted_exchanges_keys_again(
    purifier: FakeDevice,
) -> None:
    async with client(purifier) as philips:
        await philips.async_set({"D03103": 1})
        purifier.restart()
        await philips.async_set({"D03103": 0})

    assert purifier.commands == [{"D03103": 1}, {"D03103": 0}]
    sync_requests = [
        m
        for m in purifier.received
        if m.code == Code.POST and m.payload and len(m.payload) == 8
    ]
    assert len(sync_requests) == 2


async def test_command_refused_twice_is_an_error(purifier: FakeDevice) -> None:
    purifier.refuse_commands = 2

    async with client(purifier) as philips:
        with pytest.raises(CommandRejectedError):
            await philips.async_set({"D03103": 1})


async def test_odd_key_exchange_answer_is_refused(purifier: FakeDevice) -> None:
    original = purifier._reply

    def reply(addr: Addr, request: Message, payload: bytes) -> None:
        if len(payload) == 8 and request.code == Code.POST:
            payload = b"NOT-HEX!"
        original(addr, request, payload)

    purifier._reply = reply  # type: ignore[method-assign]
    async with client(purifier) as philips:
        with pytest.raises(ProtocolError, match="key exchange"):
            await philips.async_set({"D03103": 1})


async def test_command_answer_that_is_not_json_counts_as_refused(
    purifier: FakeDevice,
) -> None:
    original = purifier._reply

    def reply(addr: Addr, request: Message, payload: bytes) -> None:
        if payload.startswith(b'{"status"'):
            payload = b"<html>"
        original(addr, request, payload)

    purifier._reply = reply  # type: ignore[method-assign]
    async with client(purifier) as philips:
        with pytest.raises(CommandRejectedError):
            await philips.async_set({"D03103": 1})


async def test_status_with_an_odd_code_is_unreadable(purifier: FakeDevice) -> None:
    with pytest.raises(ProtocolError, match="response code"):
        decode_status(Message(MessageType.NON, Code.CHANGED, 1))
    not_an_object = Message(
        MessageType.NON,
        Code.CONTENT,
        1,
        payload=__import__("aiophilipsair")
        .encryption.encrypt(json.dumps({"state": {"reported": [1]}}), "00000001")
        .encode(),
    )
    with pytest.raises(ProtocolError, match="not an object"):
        decode_status(not_an_object)


async def test_closing_fails_what_is_waiting(purifier: FakeDevice) -> None:
    purifier.silent = True
    philips = PhilipsAirClient("127.0.0.1", purifier.port, timeout=5, attempts=1)
    task = asyncio.ensure_future(philips.async_get_info())
    await asyncio.sleep(0.05)
    philips.close()

    with pytest.raises(CannotConnectError, match="closed"):
        await task
