"""A device kept up to date: status, availability, commands."""

import asyncio
from collections.abc import Callable, Mapping
import contextlib
import logging
from typing import Final

from .client import ControlValue, PhilipsAirClient
from .const import DEFAULT_PORT
from .exceptions import PhilipsAirError
from .models import ModelProfile, profile_for
from .status import DeviceInfo, DeviceStatus, FilterCounter

_LOGGER = logging.getLogger(__name__)

# How often the device is checked and its observation renewed.
HEARTBEAT_INTERVAL: Final = 60.0
# How often instead, for a while after (re)connecting, until a status comes:
# a device may take a new observer only some time after it registered (see
# the client module).
EAGER_RENEWAL_INTERVAL: Final = 5.0
EAGER_RENEWAL_PERIOD: Final = 60.0
# When to ask a silent device for its status, counted from (re)connecting.
STATUS_REQUEST_DELAYS: Final = (20.0, 180.0, 600.0)
# How long a device may answer, yet send no status though asked, before it
# is taken to keep it from us: most likely it serves as many observers as it
# can (an AC4220 three), and a place frees itself only minutes after one goes.
STATUS_OVERDUE_AFTER: Final = 240.0
# Waits between attempts to reach a device that stopped answering.
RECONNECT_DELAYS: Final = (5.0, 15.0, 30.0, 60.0)
# How long a device that has sent its status may then stay silent before it
# is asked for it again, as after connecting. In Home Assistant's history
# of an AC4220 and an HU5710, 99 % of the gaps between changes were under 5
# minutes. Yet that AC4220 (Wi-Fi firmware AWS_Philips_AIR_Combo@86) once
# stopped pushing for 83 minutes, to a new observer too, while it answered
# every request, and pushed again 10 seconds after being asked. Owners of
# an AC2210 and an AC0950 with that firmware report such silences too
# (issues 172 and 218 of tinkerologie/ha-philips-airpurifier).
SILENCE_LIMIT: Final = 600.0

type Listener = Callable[[], None]


class PhilipsAirDevice:
    """One device, kept up to date in the background.

    ``async_start`` identifies the device and starts watching it. From then
    on, listeners are called whenever the status or the availability
    changes. The device is available while it answers; its status is None
    until it sends one, which a device that changes nothing does only when
    asked (see ``request_status``).
    """

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        *,
        request_status: bool = True,
        client: PhilipsAirClient | None = None,
    ) -> None:
        """Prepare to watch the device at ``host``.

        Args:
            host: Its address.
            port: Its CoAP port.
            request_status: Ask the device for its status while none has
                arrived, and when it falls silent for SILENCE_LIMIT, by
                asking it to check for firmware updates. A device not asked
                is taken to have nothing new however long it is silent.
            client: The client to use, mainly for tests.
        """
        self.host = host
        self._client = client or PhilipsAirClient(host, port)
        self._request_status = request_status
        self._listeners: list[Listener] = []
        self._task: asyncio.Task[None] | None = None
        self._status_event = asyncio.Event()
        self.info: DeviceInfo | None = None
        self.status: DeviceStatus | None = None
        self._status_at = 0.0  # loop time of the last status
        self.available = False
        # It answers but sends no status, though asked: none since
        # (re)connecting, or none since it fell silent.
        self.status_overdue = False

    @property
    def profile(self) -> ModelProfile | None:
        """What the model can do, or None for a model not described yet."""
        model = self.status.model if self.status is not None else None
        if model is None and self.info is not None:
            model = self.info.model
        return profile_for(model)

    def add_listener(self, listener: Listener) -> Callable[[], None]:
        """Call ``listener`` on every change; return a function that stops it."""
        self._listeners.append(listener)

        def remove() -> None:
            with contextlib.suppress(ValueError):
                self._listeners.remove(listener)

        return remove

    def _notify(self) -> None:
        for listener in list(self._listeners):
            try:
                listener()
            except Exception:
                _LOGGER.exception("%s: a listener failed", self.host)

    def _set_available(self, *, available: bool) -> None:
        if available != self.available:
            self.available = available
            _LOGGER.debug("%s: available=%s", self.host, available)
            self._notify()

    def _on_status(self, status: DeviceStatus) -> None:
        self.status = status
        self._status_at = asyncio.get_running_loop().time()
        self._status_event.set()
        self.available = True
        self.status_overdue = False
        self._notify()

    def _set_overdue(self, *, overdue: bool) -> None:
        if overdue != self.status_overdue:
            self.status_overdue = overdue
            if overdue:
                _LOGGER.warning(
                    "%s answers but has sent no status in %.0f s: other clients may"
                    " take every place it has for observers",
                    self.host,
                    STATUS_OVERDUE_AFTER,
                )
            self._notify()

    async def async_start(self) -> DeviceInfo:
        """Identify the device and start watching it.

        Raises:
            CannotConnectError: the device does not answer.
        """
        self.info = await self._client.async_get_info()
        await self._client.async_observe(self._on_status)
        self._set_available(available=True)
        self._task = asyncio.create_task(self._watch(), name=f"philips_air {self.host}")
        return self.info

    async def async_stop(self) -> None:
        """Stop watching and close the socket."""
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self._client.stop_observing()
        self._client.close()

    async def async_set(self, values: Mapping[str, ControlValue]) -> None:
        """Change settings; the device pushes its new status in reply."""
        await self._client.async_set(values)

    async def async_reset_filter(self, counter: FilterCounter) -> None:
        """Start a filter's countdown over, once it is cleaned or replaced.

        Its hours left go back to the full count its status tells. Told that
        its filter was replaced, a device starts counting down to cleaning
        anew too, as a new filter is clean: the AC4220 and the HU5710 do.

        Raises:
            PhilipsAirError: no status has told this countdown yet.
        """
        filters = self.status.filters if self.status is not None else {}
        if counter not in filters:
            raise PhilipsAirError(f"{self.host} has not reported its {counter} hours")
        await self.async_set(filters[counter].reset_values)

    async def async_request_status(self) -> None:
        """Ask the device to push its status now (it checks for firmware)."""
        await self._client.async_request_status()

    async def _watch(self) -> None:
        """Check the device, renew the observation, ask for a missing status."""
        loop = asyncio.get_running_loop()
        failures = 0
        connected_at = loop.time()
        next_check = self._next_check(connected_at)
        requests_made = 0
        while True:
            wake = next_check
            if self._wants_status(requests_made):
                wake = min(wake, connected_at + STATUS_REQUEST_DELAYS[requests_made])
            await asyncio.sleep(max(0.0, wake - loop.time()))

            if (
                self._wants_status(requests_made)
                and loop.time() >= connected_at + STATUS_REQUEST_DELAYS[requests_made]
            ):
                requests_made += 1
                try:
                    await self._client.async_request_status()
                except PhilipsAirError as err:
                    _LOGGER.debug(
                        "%s: could not ask for the status: %s", self.host, err
                    )

            if loop.time() < next_check:
                continue
            try:
                await self._client.async_get_info()
                await self._client.async_observe(self._on_status)
            except PhilipsAirError as err:
                failures += 1
                self.status_overdue = False  # unreachable says more
                self._set_available(available=False)
                delay = RECONNECT_DELAYS[min(failures, len(RECONNECT_DELAYS)) - 1]
                _LOGGER.debug(
                    "%s: unreachable (%s), retrying in %s s", self.host, err, delay
                )
                self._client.close()
                await asyncio.sleep(delay)
                # Start over: the device may have restarted meanwhile.
                connected_at = next_check = loop.time()
                requests_made = 0
                self._status_event.clear()
                continue
            if failures:
                _LOGGER.info("%s: reachable again", self.host)
                failures = 0
            self._set_available(available=True)
            if self._fell_silent():
                _LOGGER.info(
                    "%s: no status for %.0f s, asking for it",
                    self.host,
                    loop.time() - self._status_at,
                )
                # As after connecting: ask, then tell if it stays away.
                connected_at = loop.time()
                requests_made = 0
                self._status_event.clear()
            self._set_overdue(
                overdue=self._request_status
                and not self._status_event.is_set()
                and loop.time() - connected_at >= STATUS_OVERDUE_AFTER
            )
            next_check = self._next_check(connected_at)

    def _next_check(self, connected_at: float) -> float:
        now = asyncio.get_running_loop().time()
        if (
            not self._status_event.is_set()
            and now - connected_at < EAGER_RENEWAL_PERIOD
        ):
            return now + EAGER_RENEWAL_INTERVAL
        return now + HEARTBEAT_INTERVAL

    def _fell_silent(self) -> bool:
        """Whether a device that sent its status has said nothing for long."""
        return (
            self._request_status
            and self._status_event.is_set()
            and asyncio.get_running_loop().time() - self._status_at >= SILENCE_LIMIT
        )

    def _wants_status(self, requests_made: int) -> bool:
        return (
            self._request_status
            and not self._status_event.is_set()
            and requests_made < len(STATUS_REQUEST_DELAYS)
        )
