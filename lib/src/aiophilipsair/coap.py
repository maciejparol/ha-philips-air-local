"""The small part of CoAP (RFC 7252) and its Observe option (RFC 7641) in use.

The devices answer every request with a non-confirmable (NON) message and
push status changes the same way, so this module needs no retransmission
layer of its own: the client retries a request that times out. It still
acknowledges confirmable messages and rejects notifications that nobody
observes any more, which is the only way to make a device stop sending them.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import IntEnum
import logging
import secrets
import struct
from typing import Self, cast

from .exceptions import CannotConnectError, ProtocolError

_LOGGER = logging.getLogger(__name__)

VERSION = 1
PAYLOAD_MARKER = 0xFF
_HEADER = struct.Struct("!BBH")
_MAX_TOKEN_LENGTH = 8
_NIBBLE_ONE_BYTE = 13
_NIBBLE_TWO_BYTES = 14
_NIBBLE_RESERVED = 15
_ONE_BYTE_OFFSET = 13
_TWO_BYTES_OFFSET = 269
_OBSERVE_WRAP = 1 << 24
_OBSERVE_HALF = 1 << 23
# RFC 7641 3.4: after this long, a notification counts as newer whatever its number.
_OBSERVE_FRESHNESS = 128.0


class MessageType(IntEnum):
    """The four kinds of CoAP message."""

    CON = 0
    NON = 1
    ACK = 2
    RST = 3


class Code(IntEnum):
    """Method and response codes, as class << 5 | detail."""

    EMPTY = 0x00
    GET = 0x01
    POST = 0x02
    CREATED = 0x41
    CHANGED = 0x44
    CONTENT = 0x45


class Option(IntEnum):
    """Option numbers."""

    OBSERVE = 6
    URI_PATH = 11
    CONTENT_FORMAT = 12
    MAX_AGE = 14


def encode_uint(value: int) -> bytes:
    """Encode an option's unsigned integer in as few bytes as it takes."""
    return value.to_bytes((value.bit_length() + 7) // 8, "big")


def decode_uint(value: bytes) -> int:
    """Decode an option's unsigned integer; no bytes mean zero."""
    return int.from_bytes(value, "big")


def _option_nibble(value: int) -> tuple[int, bytes]:
    if value < _ONE_BYTE_OFFSET:
        return value, b""
    if value < _TWO_BYTES_OFFSET:
        return _NIBBLE_ONE_BYTE, bytes([value - _ONE_BYTE_OFFSET])
    return _NIBBLE_TWO_BYTES, struct.pack("!H", value - _TWO_BYTES_OFFSET)


@dataclass(frozen=True, slots=True)
class Message:
    """One CoAP message."""

    mtype: MessageType
    code: int
    message_id: int
    token: bytes = b""
    options: tuple[tuple[int, bytes], ...] = ()
    payload: bytes = b""

    def option(self, number: int) -> bytes | None:
        """Return the first value of an option, or None when it is absent."""
        for option_number, value in self.options:
            if option_number == number:
                return value
        return None

    def uint_option(self, number: int) -> int | None:
        """Return an unsigned integer option, or None when it is absent."""
        value = self.option(number)
        return None if value is None else decode_uint(value)

    def encode(self) -> bytes:
        """Serialize the message for the wire."""
        if len(self.token) > _MAX_TOKEN_LENGTH:
            raise ValueError("A token is at most 8 bytes long")
        out = bytearray(
            _HEADER.pack(
                VERSION << 6 | self.mtype << 4 | len(self.token),
                self.code,
                self.message_id,
            )
        )
        out += self.token
        previous = 0
        for number, value in sorted(self.options, key=lambda option: option[0]):
            delta, delta_extra = _option_nibble(number - previous)
            length, length_extra = _option_nibble(len(value))
            out.append(delta << 4 | length)
            out += delta_extra + length_extra + value
            previous = number
        if self.payload:
            out.append(PAYLOAD_MARKER)
            out += self.payload
        return bytes(out)

    @classmethod
    def decode(cls, data: bytes) -> Self:
        """Parse a message from the wire, raising ProtocolError if malformed."""
        try:
            return cls._decode(data)
        except (IndexError, struct.error, ValueError) as err:
            raise ProtocolError(f"Malformed CoAP message: {err}") from err

    @classmethod
    def _decode(cls, data: bytes) -> Self:
        first, code, message_id = _HEADER.unpack_from(data)
        if first >> 6 != VERSION:
            raise ValueError("unknown version")
        token_length = first & 0x0F
        if token_length > _MAX_TOKEN_LENGTH:
            raise ValueError("token too long")
        index = _HEADER.size + token_length
        if index > len(data):
            raise ValueError("truncated token")
        token = data[_HEADER.size : index]
        options: list[tuple[int, bytes]] = []
        number = 0
        payload = b""
        while index < len(data):
            byte = data[index]
            index += 1
            if byte == PAYLOAD_MARKER:
                payload = data[index:]
                if not payload:
                    raise ValueError("payload marker without a payload")
                break
            delta, index = cls._extended(byte >> 4, data, index)
            length, index = cls._extended(byte & 0x0F, data, index)
            if index + length > len(data):
                raise ValueError("truncated option")
            number += delta
            options.append((number, data[index : index + length]))
            index += length
        return cls(
            MessageType(first >> 4 & 0x03),
            code,
            message_id,
            token,
            tuple(options),
            payload,
        )

    @staticmethod
    def _extended(nibble: int, data: bytes, index: int) -> tuple[int, int]:
        if nibble == _NIBBLE_ONE_BYTE:
            return data[index] + _ONE_BYTE_OFFSET, index + 1
        if nibble == _NIBBLE_TWO_BYTES:
            (value,) = struct.unpack_from("!H", data, index)
            return value + _TWO_BYTES_OFFSET, index + 2
        if nibble == _NIBBLE_RESERVED:
            raise ValueError("reserved option nibble")
        return nibble, index


def uri_path(path: str) -> tuple[tuple[int, bytes], ...]:
    """Split a path into Uri-Path options."""
    return tuple(
        (Option.URI_PATH, segment.encode()) for segment in path.strip("/").split("/")
    )


def observe_is_newer(previous: int | None, current: int, elapsed: float) -> bool:
    """Tell whether a notification is newer than the last one, per RFC 7641 3.4."""
    if previous is None or elapsed > _OBSERVE_FRESHNESS:
        return True
    return (previous < current and current - previous < _OBSERVE_HALF) or (
        previous > current and previous - current > _OBSERVE_HALF
    )


@dataclass(slots=True)
class _Observation:
    callback: Callable[[Message], None]
    last_number: int | None = None
    last_time: float = field(default=0.0)


class CoapEndpoint(asyncio.DatagramProtocol):
    """A UDP socket connected to one device.

    Requests are matched to their responses by token. A token can also be
    observed: every message that carries it, including the response to the
    request that registered it, goes to the observation's callback.
    """

    def __init__(self) -> None:
        """Create an endpoint; open() connects it."""
        self._transport: asyncio.DatagramTransport | None = None
        self._pending: dict[bytes, asyncio.Future[Message]] = {}
        self._observations: dict[bytes, _Observation] = {}
        self._message_id = secrets.randbelow(1 << 16)
        self._closed = asyncio.Event()

    @classmethod
    async def open(cls, host: str, port: int) -> Self:
        """Open a socket connected to the device."""
        loop = asyncio.get_running_loop()
        try:
            _, endpoint = await loop.create_datagram_endpoint(
                cls, remote_addr=(host, port)
            )
        except (OSError, OverflowError) as err:  # OverflowError: port out of range
            raise CannotConnectError(f"Cannot open a socket to {host}: {err}") from err
        return endpoint

    @property
    def is_open(self) -> bool:
        """Tell whether the socket is still usable."""
        return self._transport is not None and not self._closed.is_set()

    def close(self) -> None:
        """Close the socket and fail whatever is still waiting for an answer."""
        if self._transport is not None:
            self._transport.close()
        self._shut(CannotConnectError("Connection closed"))

    def new_token(self) -> bytes:
        """Return a token that no request of this endpoint is using."""
        while True:
            token = secrets.token_bytes(4)
            if token not in self._pending and token not in self._observations:
                return token

    def _next_message_id(self) -> int:
        self._message_id = (self._message_id + 1) & 0xFFFF
        return self._message_id

    def send(
        self,
        code: Code,
        path: str,
        *,
        payload: bytes = b"",
        observe: int | None = None,
        token: bytes | None = None,
    ) -> bytes:
        """Send a NON request without waiting for anything; return its token."""
        if self._transport is None or self._closed.is_set():
            raise CannotConnectError("Connection closed")
        token = token or self.new_token()
        options = uri_path(path)
        if observe is not None:
            options = ((Option.OBSERVE, encode_uint(observe)), *options)
        message = Message(
            MessageType.NON, code, self._next_message_id(), token, options, payload
        )
        self._transport.sendto(message.encode())
        return token

    async def request(
        self,
        code: Code,
        path: str,
        *,
        payload: bytes = b"",
        wait: float,
    ) -> Message:
        """Send a NON request and wait for its response."""
        if self._transport is None or self._closed.is_set():
            raise CannotConnectError("Connection closed")
        token = self.new_token()
        future: asyncio.Future[Message] = asyncio.get_running_loop().create_future()
        self._pending[token] = future
        try:
            self.send(code, path, payload=payload, token=token)
            async with asyncio.timeout(wait):
                return await future
        except TimeoutError as err:
            raise CannotConnectError(f"No answer to {path} in {wait} s") from err
        finally:
            if self._pending.get(token) is future:
                del self._pending[token]

    def observe(self, token: bytes, callback: Callable[[Message], None]) -> None:
        """Pass every message carrying ``token`` to ``callback``."""
        self._observations[token] = _Observation(callback)

    def forget(self, token: bytes) -> None:
        """Stop observing ``token``: its next notification is rejected."""
        self._observations.pop(token, None)

    # asyncio.DatagramProtocol

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        """Keep the transport the loop created."""
        self._transport = cast("asyncio.DatagramTransport", transport)

    def datagram_received(self, data: bytes, addr: tuple[str | int, ...]) -> None:
        """Route a datagram to the request or observation it answers."""
        try:
            message = Message.decode(data)
        except ProtocolError:
            _LOGGER.debug("Ignoring a malformed datagram from %s", addr[0])
            return
        if message.mtype is MessageType.CON:
            self._send_empty(MessageType.ACK, message.message_id)
        if message.mtype in {MessageType.ACK, MessageType.RST} and not message.token:
            return
        handled = False
        if (observation := self._observations.get(message.token)) is not None:
            handled = True
            self._notify(observation, message)
        future = self._pending.get(message.token)
        if future is not None and not future.done():
            handled = True
            future.set_result(message)
        if not handled and message.option(Option.OBSERVE) is not None:
            # A notification for an observation that is over: RFC 7641 3.6.
            self._send_empty(MessageType.RST, message.message_id)

    def _notify(self, observation: _Observation, message: Message) -> None:
        number = message.uint_option(Option.OBSERVE)
        now = asyncio.get_running_loop().time()
        if number is not None:
            if not observe_is_newer(
                observation.last_number, number, now - observation.last_time
            ):
                _LOGGER.debug("Dropping a stale notification %s", number)
                return
            observation.last_number = number
            observation.last_time = now
        observation.callback(message)

    def _send_empty(self, mtype: MessageType, message_id: int) -> None:
        if self._transport is not None and not self._closed.is_set():
            self._transport.sendto(Message(mtype, Code.EMPTY, message_id).encode())

    def error_received(self, exc: Exception) -> None:
        """Fail the waiting requests at once: the device is not listening."""
        _LOGGER.debug("Socket error: %s", exc)
        error = CannotConnectError(f"Device unreachable: {exc}")
        for future in self._pending.values():
            if not future.done():
                future.set_exception(error)

    def connection_lost(self, exc: Exception | None) -> None:
        """Fail every request still waiting for an answer."""
        self._shut(CannotConnectError(f"Connection lost: {exc}"))

    def _shut(self, error: Exception) -> None:
        self._closed.set()
        for future in self._pending.values():
            if not future.done():
                future.set_exception(error)
        self._pending.clear()
        self._observations.clear()
