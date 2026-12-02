"""The CoAP message format."""

import pytest

from aiophilipsair import ProtocolError
from aiophilipsair.coap import (
    Code,
    Message,
    MessageType,
    Option,
    decode_uint,
    encode_uint,
    observe_is_newer,
    uri_path,
)


def test_round_trip() -> None:
    message = Message(
        MessageType.NON,
        Code.GET,
        0xBEEF,
        b"\x01\x02\x03\x04",
        ((Option.OBSERVE, b""), *uri_path("/sys/dev/status")),
        b"payload",
    )

    decoded = Message.decode(message.encode())

    assert decoded == message
    assert decoded.option(Option.URI_PATH) == b"sys"
    assert decoded.uint_option(Option.OBSERVE) == 0
    assert decoded.option(Option.MAX_AGE) is None
    assert decoded.uint_option(Option.MAX_AGE) is None


@pytest.mark.parametrize(
    ("number", "length"),
    [(12, 12), (13, 13), (268, 268), (269, 269), (300, 1000)],
)
def test_extended_option_deltas_and_lengths(number: int, length: int) -> None:
    message = Message(MessageType.CON, Code.POST, 1, b"", ((number, b"x" * length),))

    assert Message.decode(message.encode()).options == ((number, b"x" * length),)


def test_options_are_sorted_on_the_wire() -> None:
    message = Message(
        MessageType.NON,
        Code.GET,
        1,
        b"",
        ((Option.MAX_AGE, b"\x3c"), (Option.OBSERVE, b"")),
    )

    assert [n for n, _ in Message.decode(message.encode()).options] == [6, 14]


def test_the_wire_format_of_a_real_notification() -> None:
    """A notification header as an AC4220 sends it."""
    data = bytes.fromhex("5445dad3856806c96101613221 3c".replace(" ", "")) + b"\xffABC"

    message = Message.decode(data)

    assert message.mtype is MessageType.NON
    assert message.code == Code.CONTENT
    assert message.token == bytes.fromhex("856806c9")
    assert message.uint_option(Option.OBSERVE) == 1
    assert message.uint_option(Option.CONTENT_FORMAT) == 0x32
    assert message.uint_option(Option.MAX_AGE) == 60
    assert message.payload == b"ABC"


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\x40\x01",  # header cut short
        b"\x80\x01\x00\x01",  # version 2
        b"\x49\x01\x00\x01" + b"\x00" * 9,  # token of 9 bytes
        b"\x44\x01\x00\x01\x01",  # token cut short
        b"\x40\x01\x00\x01\xff",  # payload marker without a payload
        b"\x40\x01\x00\x01\xf0",  # reserved option delta
        b"\x40\x01\x00\x01\x0f",  # reserved option length
        b"\x40\x01\x00\x01\x03ab",  # option value cut short
        b"\x40\x01\x00\x01\xd0",  # extended delta cut short
    ],
)
def test_malformed_messages_are_refused(data: bytes) -> None:
    with pytest.raises(ProtocolError):
        Message.decode(data)


def test_a_token_longer_than_8_bytes_cannot_be_sent() -> None:
    with pytest.raises(ValueError, match="8 bytes"):
        Message(MessageType.NON, Code.GET, 1, b"x" * 9).encode()


@pytest.mark.parametrize(
    ("value", "encoded"), [(0, b""), (1, b"\x01"), (60, b"\x3c"), (256, b"\x01\x00")]
)
def test_uint(value: int, encoded: bytes) -> None:
    assert encode_uint(value) == encoded
    assert decode_uint(encoded) == value


@pytest.mark.parametrize(
    ("previous", "current", "elapsed", "newer"),
    [
        (None, 5, 0.0, True),
        (1, 2, 0.0, True),
        (2, 1, 0.0, False),
        (2, 2, 0.0, False),
        ((1 << 24) - 1, 0, 0.0, True),  # wrapped around
        (0, (1 << 24) - 1, 0.0, False),
        (5, 1, 200.0, True),  # too long ago to compare
    ],
)
def test_observe_freshness(
    previous: int | None, current: int, elapsed: float, newer: bool
) -> None:
    assert observe_is_newer(previous, current, elapsed) is newer
