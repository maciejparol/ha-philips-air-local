"""A device on localhost that behaves like the real ones, for tests.

It answers /sys/dev/info at once, pushes its status only when something
changes (or when asked to check for firmware), encrypts the status with a
counter of its own and refuses commands that reuse an old client counter.
"""

import asyncio
from dataclasses import dataclass, field
import json
from typing import Any, cast

from aiophilipsair import encryption
from aiophilipsair.coap import Code, Message, MessageType, Option, encode_uint


@dataclass
class FakeDevice(asyncio.DatagramProtocol):
    """The device. Start it with ``await FakeDevice.start(status)``."""

    status: dict[str, Any]
    info: dict[str, str] = field(
        default_factory=lambda: {
            "product_id": "0" * 32,
            "device_id": "f" * 32,
            "name": "Test",
            "type": "Unicorn",
            "modelid": "AC4220/12",
            "swversion": "0.0.0",
            "option": "119",
        }
    )
    silent: bool = False
    refuse_commands: int = 0
    # Observe registrations to take no notice of, as a busy device may.
    ignore_registrations: int = 0
    received: list[Message] = field(default_factory=list)
    commands: list[dict[str, Any]] = field(default_factory=list)
    resets: list[tuple[str, int]] = field(default_factory=list)
    # Observe sequence number of each observer, and which observer each sent
    # notification went to, to drop the observer that rejects it.
    observers: dict[tuple[tuple[str, int], bytes], int] = field(default_factory=dict)
    _sent: dict[int, tuple[tuple[str, int], bytes]] = field(default_factory=dict)
    transport: asyncio.DatagramTransport | None = None
    _device_key: int = 0x10000000
    _client_key: int | None = None
    _message_id: int = 1000

    @classmethod
    async def start(cls, status: dict[str, Any], **kwargs: Any) -> FakeDevice:
        device = cls(dict(status), **kwargs)
        loop = asyncio.get_running_loop()
        await loop.create_datagram_endpoint(lambda: device, local_addr=("127.0.0.1", 0))
        return device

    @property
    def port(self) -> int:
        assert self.transport is not None
        return cast("tuple[str, int]", self.transport.get_extra_info("sockname"))[1]

    def close(self) -> None:
        if self.transport is not None:
            self.transport.close()

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = cast("asyncio.DatagramTransport", transport)

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        message = Message.decode(data)
        self.received.append(message)
        if self.silent:
            return
        if message.mtype is MessageType.RST:
            self.resets.append((addr[0], message.message_id))
            observer = self._sent.pop(message.message_id, None)
            if observer is not None:
                self.observers.pop(observer, None)
            return
        path = "/" + "/".join(
            value.decode()
            for number, value in message.options
            if number == Option.URI_PATH
        )
        if path == "/sys/dev/info":
            self._reply(addr, message, json.dumps(self.info).encode())
        elif path == "/sys/dev/sync":
            self._client_key = 0x0000000A
            self._reply(addr, message, f"{self._client_key:08X}".encode())
        elif path == "/sys/dev/status" and message.uint_option(Option.OBSERVE) == 1:
            self.observers.pop((addr, message.token), None)
        elif path == "/sys/dev/status" and message.option(Option.OBSERVE) is not None:
            if self.ignore_registrations:
                self.ignore_registrations -= 1
                return
            self.observers.setdefault((addr, message.token), 0)
        elif path == "/sys/dev/control":
            self._reply(
                addr, message, json.dumps(self._control(message.payload)).encode()
            )

    def _control(self, payload: bytes) -> dict[str, str]:
        text = payload.decode()
        key = int(text[:8], 16)
        if self.refuse_commands > 0:
            self.refuse_commands -= 1
            return {"status": "failed"}
        if self._client_key is None or key <= self._client_key:
            return {"status": "failed"}
        self._client_key = key
        desired = json.loads(encryption.decrypt(text))["state"]["desired"]
        values = {
            k: v
            for k, v in desired.items()
            if k not in {"CommandType", "DeviceId", "EnduserId"}
        }
        self.commands.append(values)
        if values.pop("otacheck", False):
            self.push(StatusType="control")
        elif any(self.status.get(k) != v for k, v in values.items()):
            self.change(StatusType="control", **values)
        return {"status": "success"}

    def _reply(self, addr: tuple[str, int], request: Message, payload: bytes) -> None:
        self._send(
            addr,
            Message(
                MessageType.NON,
                Code.CONTENT,
                self._next_id(),
                request.token,
                (),
                payload,
            ),
        )

    def _next_id(self) -> int:
        self._message_id += 1
        return self._message_id

    def _send(self, addr: tuple[str, int], message: Message) -> None:
        assert self.transport is not None
        self.transport.sendto(message.encode(), addr)

    def change(self, **values: Any) -> None:
        """Change the status and push it to every observer."""
        self.status.update(values)
        self.push()

    def push(self, **extra: Any) -> None:
        """Push the status to every observer without changing it."""
        self._device_key += 1
        document = json.dumps({"state": {"reported": {**self.status, **extra}}})
        payload = encryption.encrypt(document, f"{self._device_key:08X}").encode()
        for (addr, token), number in list(self.observers.items()):
            message_id = self._next_id()
            self.observers[(addr, token)] = number + 1
            self._sent[message_id] = (addr, token)
            self._send(
                addr,
                Message(
                    MessageType.NON,
                    Code.CONTENT,
                    message_id,
                    token,
                    (
                        (Option.OBSERVE, encode_uint(number + 1)),
                        (Option.CONTENT_FORMAT, b"\x32"),
                        (Option.MAX_AGE, encode_uint(60)),
                    ),
                    payload,
                ),
            )

    def restart(self) -> None:
        """Forget every observer and the client counter, as a reboot does."""
        self.observers.clear()
        self._client_key = None
