"""Payload encryption."""

import pytest

from aiophilipsair import DecryptionError, encryption


def test_round_trip() -> None:
    payload = encryption.encrypt('{"state":{"reported":{"D03102":1}}}', "0A1B2C3D")

    assert payload.startswith("0A1B2C3D")
    assert encryption.decrypt(payload) == '{"state":{"reported":{"D03102":1}}}'


def test_known_answer() -> None:
    """Byte for byte what the devices expect."""
    assert encryption.encrypt("{}", "00000001") == (
        "00000001"
        "0498FD880559FCEA22DD8274BFDBFF36"
        "AE1AF60DE329E5CDC94810042F1C0F50975042F4C05625BF7CE728B925E7754F"
    )


def test_tampered_payload_is_refused() -> None:
    payload = encryption.encrypt("{}", "00000001")
    tampered = payload[:8] + ("0" if payload[8] != "0" else "1") + payload[9:]

    with pytest.raises(DecryptionError, match="Digest"):
        encryption.decrypt(tampered)


@pytest.mark.parametrize("payload", ["", "0000", "0" * 71])
def test_short_payload_is_refused(payload: str) -> None:
    with pytest.raises(DecryptionError):
        encryption.decrypt(payload)


def test_bad_ciphertext_is_refused() -> None:
    key, ciphertext = "00000001", "ABCD"
    digest = encryption._digest(key, ciphertext)

    with pytest.raises(DecryptionError):
        encryption.decrypt(key + ciphertext + digest)


@pytest.mark.parametrize(
    ("key", "following"),
    [("00000000", "00000001"), ("0000000F", "00000010"), ("FFFFFFFF", "00000000")],
)
def test_next_key(key: str, following: str) -> None:
    assert encryption.next_key(key) == following
