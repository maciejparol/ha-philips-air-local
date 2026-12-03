"""The Air+ protocol on top of CoAP: identity, status, commands.

How the devices behave, as measured on an AC4220 and an HU5710:

* ``/sys/dev/info`` answers at once, unencrypted: it identifies the device
  and tells that it is up.
* ``/sys/dev/status`` answers only an Observe registration, and only at the
  device's next change. A purifier changes something every few seconds; a
  humidifier standing still can stay silent for hours. Every change is then
  pushed to every registered observer.
* Re-registering with the same token does not duplicate notifications, so
  renewing a registration now and then is safe. It also brings it back after
  the device restarts and forgets its observers.
* A device serves a few observers only. An AC4220 pushed to three at once;
  a fourth heard nothing, even after one of the three cancelled its
  observation (RFC 7641 3.6), until a place freed itself minutes after an
  observer stopped renewing. An observation is still cancelled before its
  socket closes, which costs nothing and other firmware may honour, and a
  new one is renewed often until its first status, to take a place as soon
  as one frees.
* The only known way to make a device push its status without changing a
  setting is to ask it to check for firmware (``otacheck``). It answers
  within a second or two, though not when asked again within a few minutes.
* Commands are best sent one at a time. Sent two at once from one socket,
  an AC4220 confirmed every one, yet left 3 of 46 undone; of 34 sent one
  after the other, none. It keeps one command counter for all its clients:
  a command from another one, such as the Air+ app, leaves ours behind, so
  the next is refused and goes again after a new key exchange.
"""

import asyncio
from collections.abc import Callable, Mapping
import json
import logging
import secrets
from types import TracebackType
from typing import Any, Final, Self

from . import encryption
from .coap import CoapEndpoint, Code, Message
from .const import DEFAULT_PORT, Key
from .exceptions import CannotConnectError, CommandRejectedError, ProtocolError
from .status import DeviceInfo, DeviceStatus

_LOGGER = logging.getLogger(__name__)

DEFAULT_TIMEOUT: Final = 5.0
DEFAULT_ATTEMPTS: Final = 3

INFO_PATH: Final = "/sys/dev/info"
STATUS_PATH: Final = "/sys/dev/status"
CONTROL_PATH: Final = "/sys/dev/control"
SYNC_PATH: Final = "/sys/dev/sync"

type ControlValue = int | str | bool


def decode_status(message: Message) -> DeviceStatus:
    """Decrypt a status message and return what the device reports."""
    if message.code != Code.CONTENT:
        raise ProtocolError(f"Unexpected response code {message.code:#04x}")
    try:
        document = json.loads(encryption.decrypt(message.payload.decode("ascii")))
        reported = document["state"]["reported"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as err:
        raise ProtocolError(f"Unreadable status: {err}") from err
    if not isinstance(reported, dict):
        raise ProtocolError("The reported state is not an object")
    return DeviceStatus(reported)


class PhilipsAirClient:
    """One socket to one device.

    The socket and the observation token live as long as the client, so the
    device sees one and the same observer however often it is renewed.
    """

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        attempts: int = DEFAULT_ATTEMPTS,
    ) -> None:
        """Prepare a client; nothing is sent before the first call."""
        self.host = host
        self.port = port
        self._timeout = timeout
        self._attempts = attempts
        self._endpoint: CoapEndpoint | None = None
        self._key: str | None = None
        self._observe_token: bytes | None = None
        self._on_status: Callable[[DeviceStatus], None] | None = None
        self._commands = asyncio.Lock()  # one at a time, see the module

    async def __aenter__(self) -> Self:
        """Open the socket."""
        await self._open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the socket."""
        self.close()

    async def _open(self) -> CoapEndpoint:
        if self._endpoint is None or not self._endpoint.is_open:
            self._endpoint = await CoapEndpoint.open(self.host, self.port)
            self._key = None
            if self._on_status is not None:
                self._listen(self._endpoint, self._on_status)
        return self._endpoint

    def close(self) -> None:
        """Close the socket, cancelling the observation; the next call reopens it."""
        self._cancel_observation()
        if self._endpoint is not None:
            self._endpoint.close()
            self._endpoint = None
        self._key = None
        self._observe_token = None

    def _cancel_observation(self) -> None:
        """Deregister at the device (RFC 7641 3.6), then refuse what still comes."""
        endpoint, token = self._endpoint, self._observe_token
        if endpoint is None or token is None:
            return
        endpoint.forget(token)
        if endpoint.is_open:
            endpoint.send(Code.GET, STATUS_PATH, observe=1, token=token)

    async def _request(self, code: Code, path: str, *, payload: bytes = b"") -> Message:
        """Send a request, sending it again while the device stays silent."""
        error = CannotConnectError(f"No attempt to reach {self.host}")
        for attempt in range(1, self._attempts + 1):
            endpoint = await self._open()
            try:
                return await endpoint.request(
                    code, path, payload=payload, wait=self._timeout
                )
            except CannotConnectError as err:
                error = err
                _LOGGER.debug(
                    "%s: attempt %s of %s at %s failed: %s",
                    self.host,
                    attempt,
                    self._attempts,
                    path,
                    err,
                )
        raise error

    async def async_get_info(self) -> DeviceInfo:
        """Identify the device; it answers at once, so this also tells it is up."""
        message = await self._request(Code.GET, INFO_PATH)
        try:
            document = json.loads(message.payload)
        except ValueError as err:
            raise ProtocolError(f"Unreadable device info: {err}") from err
        if not isinstance(document, dict):
            raise ProtocolError("The device info is not an object")
        info = DeviceInfo.from_json(document)
        if not info.device_id:
            raise ProtocolError("The device info has no device id")
        return info

    def _listen(
        self, endpoint: CoapEndpoint, on_status: Callable[[DeviceStatus], None]
    ) -> None:
        if self._observe_token is None:
            self._observe_token = endpoint.new_token()

        def notified(message: Message) -> None:
            try:
                status = decode_status(message)
            except ProtocolError as err:
                _LOGGER.debug("%s: ignoring a notification: %s", self.host, err)
                return
            on_status(status)

        endpoint.observe(self._observe_token, notified)

    async def async_observe(self, on_status: Callable[[DeviceStatus], None]) -> None:
        """Register, or renew, the observation of the status.

        It returns at once: the device sends the status at its next change,
        and every change after that, to ``on_status``. Call it again now and
        then; a device that restarted has forgotten its observers.
        """
        self._on_status = on_status
        endpoint = await self._open()
        self._listen(endpoint, on_status)
        endpoint.send(Code.GET, STATUS_PATH, observe=0, token=self._observe_token)

    def stop_observing(self) -> None:
        """Stop the observation, at the device too."""
        self._cancel_observation()
        self._observe_token = None
        self._on_status = None

    async def async_get_status(
        self, *, wait: float = 30.0, request_push: bool = True
    ) -> DeviceStatus:
        """Wait for the device's status.

        Args:
            wait: How long to wait, in seconds. A device that changes nothing stays
                silent, so with ``request_push`` off this can take hours.
            request_push: Ask the device to push its status at once; see
                :meth:`async_request_status`.
        """
        received: asyncio.Future[DeviceStatus] = (
            asyncio.get_running_loop().create_future()
        )

        def on_status(status: DeviceStatus) -> None:
            if not received.done():
                received.set_result(status)

        previous = self._on_status
        await self.async_observe(on_status)
        try:
            if request_push:
                await self.async_request_status()
            async with asyncio.timeout(wait):
                return await received
        except TimeoutError as err:
            raise CannotConnectError(f"No status from {self.host} in {wait} s") from err
        finally:
            if previous is not None:
                self._on_status = previous
                if self._endpoint is not None:
                    self._listen(self._endpoint, previous)
            else:
                self.stop_observing()

    async def async_request_status(self) -> None:
        """Ask the device to push its status to its observers now.

        It does so by asking the device to check for new firmware, the only
        request known to make it push without changing a setting. The device
        asks Philips' servers whether an update exists; it was not seen to
        install anything. It ignores the request when asked again within a
        few minutes.
        """
        await self.async_set({Key.OTA_CHECK: True})

    async def _sync(self) -> str:
        """Exchange keys: the device answers with the counter to continue from."""
        challenge = secrets.token_hex(4).upper().encode()
        message = await self._request(Code.POST, SYNC_PATH, payload=challenge)
        key = message.payload.decode("ascii", errors="replace").strip()
        if len(key) != len(challenge) or not all(
            c in "0123456789ABCDEFabcdef" for c in key
        ):
            raise ProtocolError(f"Unexpected key exchange answer {message.payload!r}")
        self._key = key.upper()
        return self._key

    async def async_set(self, values: Mapping[str, ControlValue]) -> None:
        """Change settings, as {key: value}, for example {"D03102": 1}.

        Commands wait for the one before them to be answered.

        Raises:
            CommandRejectedError: the device refused, even after a new key
                exchange.
        """
        document = json.dumps(
            {
                "state": {
                    "desired": {
                        "CommandType": "app",
                        "DeviceId": "",
                        "EnduserId": "",
                        **values,
                    }
                }
            },
            separators=(",", ":"),
        )
        async with self._commands:
            for fresh_key in (False, True):
                key = (
                    await self._sync() if fresh_key or self._key is None else self._key
                )
                self._key = key = encryption.next_key(key)
                payload = encryption.encrypt(document, key).encode()
                message = await self._request(Code.POST, CONTROL_PATH, payload=payload)
                if _command_succeeded(message):
                    return
                _LOGGER.debug(
                    "%s: command refused (%r), exchanging keys again",
                    self.host,
                    message.payload,
                )
        raise CommandRejectedError(f"The device refused {sorted(values)}")


def _command_succeeded(message: Message) -> bool:
    try:
        answer: Any = json.loads(message.payload)
    except ValueError:
        return False
    return isinstance(answer, dict) and answer.get("status") == "success"
