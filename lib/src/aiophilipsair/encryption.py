"""Payload encryption of the Air+ generation's CoAP protocol.

Every encrypted payload is upper-case hex text::

    <key: 8 hex chars><ciphertext: hex><SHA-256 of key + ciphertext: 64 hex chars>

The key is a 32-bit counter. The MD5 digest of a fixed secret followed by the
key gives, as 32 upper-case hex characters, the AES-128 key (the first 16
characters, as ASCII) and the CBC initialization vector (the last 16). The
plaintext is padded with PKCS #7.

The device encrypts its status with a counter of its own, carried in the
payload, so reading needs nothing but this module. Commands are encrypted
with the client's counter, which starts at the value the device hands out
when the client synchronizes and goes up by one before every command.
"""

import hashlib

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .exceptions import DecryptionError

# Not a secret: the protocol fixes it, and every device uses the same one.
_SECRET = "JiangPan"  # noqa: S105
_KEY_LENGTH = 8
_DIGEST_LENGTH = 64
_BLOCK_BITS = 128
_COUNTER_MODULUS = 1 << 32


def _cipher(key: str) -> Cipher[modes.CBC]:
    # MD5 is what the protocol prescribes; it protects nothing on its own.
    material = hashlib.md5((_SECRET + key).encode(), usedforsecurity=False)
    hex_digest = material.hexdigest().upper()
    return Cipher(
        algorithms.AES(hex_digest[:16].encode()),
        modes.CBC(hex_digest[16:].encode()),
    )


def _digest(key: str, ciphertext: str) -> str:
    return hashlib.sha256((key + ciphertext).encode()).hexdigest().upper()


def encrypt(plaintext: str, key: str) -> str:
    """Encrypt ``plaintext`` with the 8-hex-character counter ``key``."""
    padder = padding.PKCS7(_BLOCK_BITS).padder()
    padded = padder.update(plaintext.encode()) + padder.finalize()
    encryptor = _cipher(key).encryptor()
    ciphertext = (encryptor.update(padded) + encryptor.finalize()).hex().upper()
    return key + ciphertext + _digest(key, ciphertext)


def decrypt(payload: str) -> str:
    """Decrypt a payload from the device, checking its digest first."""
    if len(payload) < _KEY_LENGTH + _DIGEST_LENGTH:
        raise DecryptionError("Payload too short")
    key = payload[:_KEY_LENGTH]
    ciphertext = payload[_KEY_LENGTH:-_DIGEST_LENGTH]
    if payload[-_DIGEST_LENGTH:] != _digest(key, ciphertext):
        raise DecryptionError("Digest does not match")
    try:
        decryptor = _cipher(key).decryptor()
        padded = decryptor.update(bytes.fromhex(ciphertext)) + decryptor.finalize()
        unpadder = padding.PKCS7(_BLOCK_BITS).unpadder()
        return (unpadder.update(padded) + unpadder.finalize()).decode()
    except ValueError as err:  # bad hex, length, padding or UTF-8
        raise DecryptionError(str(err)) from err


def next_key(key: str) -> str:
    """Return the counter that follows ``key``, wrapping after FFFFFFFF."""
    value = (int(key, 16) + 1) % _COUNTER_MODULUS
    return f"{value:0{_KEY_LENGTH}X}"
