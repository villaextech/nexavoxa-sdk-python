"""Event streams: ``calls.events`` follows a live call as it happens.

The API sends a ``text/event-stream``. The stream yields each event as a model and stops
after the last one, ``call.ended``::

    with client.calls.events(call.id) as events:
        for event in events:
            if event.event == "transcript" and event.data:
                print(event.data["role"], event.data["text"])

If the connection closes or drops before ``call.ended`` (the API closes every stream after an
hour), the stream connects again with ``Last-Event-ID``, so it carries on after the last event
it yielded: nothing is skipped or repeated. It does that up to ``max_retries`` times in a row
without a new event, waiting as between retries, then raises
:class:`~nexavoxa.APIConnectionError`. A reconnection answered with 409 ``call_not_live``
(the call is over and every event was sent) ends the stream quietly.

The async client's ``calls.events`` returns an :class:`AsyncStream`: ``async for`` over it,
optionally inside ``async with``. Nothing is sent until you do.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from types import TracebackType
from typing import Any, Generic, TypeVar, cast

import httpx
from pydantic import ValidationError

from .errors import APIConnectionError, APIResponseValidationError, ConflictError
from .models import NexaVoxaModel

__all__ = ["AsyncStream", "SyncStream"]

M = TypeVar("M", bound=NexaVoxaModel)
_S = TypeVar("_S", bound="SyncStream[Any]")
_A = TypeVar("_A", bound="AsyncStream[Any]")

#: The last event of a call's stream. Nothing comes after it.
END_EVENT = "call.ended"
#: The answer to a reconnection once the call is over and every event was sent.
_NOTHING_LEFT = "call_not_live"


class _Decoder:
    """Server-sent events, line by line (the WHATWG ``text/event-stream`` rules)."""

    def __init__(self) -> None:
        self._data: list[str] = []
        self._id: str | None = None

    def feed(self, line: str) -> tuple[str, str | None] | None:
        """The ``(data, id)`` of the event a blank line completes, else None."""
        if not line:
            if not self._data:
                return None
            data, self._data = "\n".join(self._data), []
            event_id, self._id = self._id, None
            return data, event_id
        if line.startswith(":"):
            return None  # a comment: the API's keep-alive
        name, _, value = line.partition(":")
        value = value.removeprefix(" ")
        if name == "data":
            self._data.append(value)
        elif name == "id" and "\0" not in value:
            self._id = value
        # "event" repeats the JSON's own "event"; "retry" is for browsers.
        return None


def _parse(response: httpx.Response, item: type[M], data: str) -> M:
    try:
        payload = json.loads(data)
    except ValueError as e:
        msg = f"An event from {response.request.url.path} is not JSON."
        raise APIResponseValidationError(msg, response=response, body=data) from e
    if not isinstance(payload, dict):
        msg = f"An event from {response.request.url.path} is not a JSON object."
        raise APIResponseValidationError(msg, response=response, body=payload)
    fields = cast("dict[str, Any]", payload)
    try:
        return item.model_validate(fields)
    except ValidationError as e:
        msg = f"An event from {response.request.url.path} does not match {item.__name__}."
        raise APIResponseValidationError(msg, response=response, body=fields) from e


def _closed_early(response: httpx.Response) -> APIConnectionError:
    msg = (
        f"The event stream closed before {END_EVENT} and could not be resumed. Call "
        "calls.events again with last_event_id=stream.last_event_id to carry on."
    )
    return APIConnectionError(msg, request=response.request)


class _BaseStream(Generic[M]):
    #: The ``id`` of the last event yielded that has one: where a reconnection resumes.
    last_event_id: str | None
    #: True once ``call.ended`` has been yielded.
    ended: bool
    #: The ``X-Request-Id`` of the current (or last) connection.
    request_id: str | None

    def __init__(
        self,
        *,
        item: type[M],
        last_event_id: str | None,
        max_reconnects: int,
        wrap_error: Callable[[httpx.HTTPError, httpx.Request], APIConnectionError],
    ) -> None:
        self._item = item
        self.last_event_id = last_event_id
        self.ended = False
        self.request_id = None
        self._max_reconnects = max_reconnects
        self._wrap_error = wrap_error
        self._response: httpx.Response | None = None
        self._finished = False

    def _event(self, response: httpx.Response, decoded: tuple[str, str | None]) -> M:
        data, event_id = decoded
        event = _parse(response, self._item, data)
        if event_id:
            self.last_event_id = event_id
        if getattr(event, "event", None) == END_EVENT:
            self.ended = True
        return event

    def _opened(self, response: httpx.Response) -> httpx.Response:
        self._response = response
        self.request_id = response.headers.get("x-request-id")
        return response

    def __repr__(self) -> str:
        return f"{type(self).__name__}(last_event_id={self.last_event_id!r}, ended={self.ended})"


class SyncStream(_BaseStream[M]):
    """The events of one call. Iterate it once; use it as a context manager to close it
    early. The connection is open from the method call until the stream ends or is closed.
    """

    def __init__(
        self,
        *,
        item: type[M],
        connect: Callable[[str | None], httpx.Response],
        pause: Callable[[int], None],
        last_event_id: str | None,
        max_reconnects: int,
        wrap_error: Callable[[httpx.HTTPError, httpx.Request], APIConnectionError],
    ) -> None:
        super().__init__(
            item=item,
            last_event_id=last_event_id,
            max_reconnects=max_reconnects,
            wrap_error=wrap_error,
        )
        self._connect = connect
        self._pause = pause
        # Opened now, so a call that is not yours (404) or is over (409) raises here.
        self._opened(connect(last_event_id))

    def _reconnect(self, failures: int) -> httpx.Response | None:
        self._pause(failures)
        try:
            return self._opened(self._connect(self.last_event_id))
        except ConflictError as e:
            if e.code == _NOTHING_LEFT:
                return None
            raise

    def __iter__(self) -> Iterator[M]:
        failures = 0  # reconnections in a row that brought no new event
        while not self._finished:
            response = self._response
            if response is None:
                response = self._reconnect(failures)
                failures += 1
                if response is None:
                    break
            dropped: httpx.TransportError | None = None
            try:
                decoder = _Decoder()
                for line in response.iter_lines():
                    decoded = decoder.feed(line)
                    if decoded is None:
                        continue
                    event = self._event(response, decoded)
                    failures = 0
                    yield event
                    if self.ended:
                        return
            except httpx.TransportError as e:
                dropped = e
            finally:
                if self.ended:
                    self._finished = True
                self._close_connection()
            if failures >= self._max_reconnects:
                self._finished = True
                if dropped is not None:
                    raise self._wrap_error(dropped, response.request) from dropped
                raise _closed_early(response)
        self._finished = True

    def _close_connection(self) -> None:
        """Close the current connection; iterating again reconnects. See :meth:`close`."""
        if self._response is not None:
            self._response.close()
            self._response = None

    def close(self) -> None:
        """Close the stream: no more events are read."""
        self._finished = True
        self._close_connection()

    def __enter__(self: _S) -> _S:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


class AsyncStream(_BaseStream[M]):
    """The events of one call, from the async client. ``async for`` it once, optionally
    inside ``async with`` to close it early. Nothing is sent until you do.
    """

    def __init__(
        self,
        *,
        item: type[M],
        connect: Callable[[str | None], Awaitable[httpx.Response]],
        pause: Callable[[int], Awaitable[None]],
        last_event_id: str | None,
        max_reconnects: int,
        wrap_error: Callable[[httpx.HTTPError, httpx.Request], APIConnectionError],
    ) -> None:
        super().__init__(
            item=item,
            last_event_id=last_event_id,
            max_reconnects=max_reconnects,
            wrap_error=wrap_error,
        )
        self._connect = connect
        self._pause = pause
        self._started = False

    async def _reconnect(self, failures: int) -> httpx.Response | None:
        await self._pause(failures)
        try:
            return self._opened(await self._connect(self.last_event_id))
        except ConflictError as e:
            if e.code == _NOTHING_LEFT:
                return None
            raise

    async def _start(self) -> None:
        if not self._started:
            self._started = True
            self._opened(await self._connect(self.last_event_id))

    def __aiter__(self) -> AsyncIterator[M]:
        return self._iterate()

    async def _iterate(self) -> AsyncIterator[M]:
        await self._start()
        failures = 0  # reconnections in a row that brought no new event
        while not self._finished:
            response = self._response
            if response is None:
                response = await self._reconnect(failures)
                failures += 1
                if response is None:
                    break
            dropped: httpx.TransportError | None = None
            try:
                decoder = _Decoder()
                async for line in response.aiter_lines():
                    decoded = decoder.feed(line)
                    if decoded is None:
                        continue
                    event = self._event(response, decoded)
                    failures = 0
                    yield event
                    if self.ended:
                        return
            except httpx.TransportError as e:
                dropped = e
            finally:
                if self.ended:
                    self._finished = True
                await self._close_connection()
            if failures >= self._max_reconnects:
                self._finished = True
                if dropped is not None:
                    raise self._wrap_error(dropped, response.request) from dropped
                raise _closed_early(response)
        self._finished = True

    async def _close_connection(self) -> None:
        """Close the current connection; iterating again reconnects. See :meth:`close`."""
        if self._response is not None:
            await self._response.aclose()
            self._response = None

    async def close(self) -> None:
        """Close the stream: no more events are read."""
        self._finished = True
        self._started = True
        await self._close_connection()

    async def __aenter__(self: _A) -> _A:
        await self._start()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()
