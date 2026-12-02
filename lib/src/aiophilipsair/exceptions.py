"""Errors raised by the client."""


class PhilipsAirError(Exception):
    """Base class of every error this library raises."""


class CannotConnectError(PhilipsAirError):
    """The device did not answer in time, or could not be reached at all."""


class ProtocolError(PhilipsAirError):
    """The device answered with something the protocol does not allow."""


class DecryptionError(ProtocolError):
    """A payload could not be decrypted, or its digest does not match."""


class CommandRejectedError(PhilipsAirError):
    """The device refused a command, even after a fresh key exchange."""
