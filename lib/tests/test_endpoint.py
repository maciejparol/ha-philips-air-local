"""The UDP endpoint: acknowledgements, rejections, socket errors."""

import asyncio
from typing import cast

import pytest

from aiophilipsair import CannotConnectError
from aiophilipsair.coap import CoapEndpoint, Code, Message, MessageType, Option

from .fake_device import FakeDevice
from .helpers import until


async def endpoint_to(device: FakeDevice) -> CoapEndpoint:
    return await CoapEndpoint.open("127.0.0.1", device.port)


def device_addr(endpoint: CoapEndpoint) -> tuple[str, int]:
    transport = cast("asyncio.DatagramTransport", endpoint._transport)
    return cast("tuple[str, int]", transport.get_extra_info("sockname"))


async def test_confirmable_messages_are_acknowledged(purifier: FakeDevice) -> None:
    endpoint = await endpoint_to(purifier)
    purifier._send(
        device_addr(endpoint), Message(MessageType.CON, Code.CONTENT, 77, b"\x01")
    )
    await until(lambda: purifier.received)
    endpoint.close()

    (ack,) = purifier.received
    assert (ack.mtype, ack.code, ack.message_id) == (MessageType.ACK, Code.EMPTY, 77)


async def test_empty_acks_garbage_and_strangers_are_ignored(
    purifier: FakeDevice,
) -> None:
    endpoint = await endpoint_to(purifier)
    addr = device_addr(endpoint)
    purifier.transport.sendto(b"\x00", addr)  # type: ignore[union-attr]
    purifier._send(addr, Message(MessageType.ACK, Code.EMPTY, 1))
    purifier._send(
        addr, Message(MessageType.NON, Code.CONTENT, 2, b"\x09")
    )  # no Observe
    purifier._send(
        addr,
        Message(
            MessageType.NON, Code.CONTENT, 3, b"\x09", ((Option.OBSERVE, b"\x01"),)
        ),
    )
    await until(lambda: purifier.received)
    endpoint.close()

    # Only the stray notification is answered, with a reset.
    assert [(m.mtype, m.message_id) for m in purifier.received] == [
        (MessageType.RST, 3)
    ]


async def test_socket_errors_fail_the_waiting_requests(purifier: FakeDevice) -> None:
    endpoint = await endpoint_to(purifier)
    purifier.silent = True
    request = asyncio.ensure_future(endpoint.request(Code.GET, "/sys/dev/info", wait=5))
    await asyncio.sleep(0.05)
    endpoint.error_received(ConnectionRefusedError())

    with pytest.raises(CannotConnectError, match="unreachable"):
        await request
    endpoint.close()


async def test_a_closed_endpoint_refuses_to_send(purifier: FakeDevice) -> None:
    endpoint = await endpoint_to(purifier)
    endpoint.close()

    assert not endpoint.is_open
    with pytest.raises(CannotConnectError):
        endpoint.send(Code.GET, "/sys/dev/info")
    with pytest.raises(CannotConnectError):
        await endpoint.request(Code.GET, "/sys/dev/info", wait=1)


async def test_lost_connection_fails_the_waiting_requests(purifier: FakeDevice) -> None:
    endpoint = await endpoint_to(purifier)
    purifier.silent = True
    request = asyncio.ensure_future(endpoint.request(Code.GET, "/sys/dev/info", wait=5))
    await asyncio.sleep(0.05)
    endpoint.connection_lost(OSError("gone"))

    with pytest.raises(CannotConnectError, match="lost"):
        await request


async def test_an_address_that_cannot_be_used_is_reported() -> None:
    with pytest.raises(CannotConnectError, match="Cannot open"):
        await CoapEndpoint.open("127.0.0.1", 70000)


async def test_tokens_are_not_reused(purifier: FakeDevice) -> None:
    endpoint = await endpoint_to(purifier)
    tokens = {endpoint.new_token() for _ in range(100)}
    endpoint.close()

    assert len(tokens) == 100
