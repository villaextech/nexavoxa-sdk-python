"""``calls.events``: the event stream of a live call, parsed, resumed and closed.

The API sends ``id``/``event``/``data`` frames and ``: keep-alive`` comments. A stream that
closes or drops before ``call.ended`` is resumed with ``Last-Event-ID``; a resumption that the
API answers with 409 ``call_not_live`` ends it quietly.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
import respx

import nexavoxa
from nexavoxa import AsyncNexaVoxa, AsyncStream, NexaVoxa, SyncStream
from nexavoxa.models import CallEvent

from .conftest import FakeClock, make_async_client, make_client

PATH = "/v1/calls/call_1/events"
SSE = {"Content-Type": "text/event-stream; charset=utf-8", "X-Request-Id": "req_s"}


def frame(event_id: str | None, name: str, **data: Any) -> str:
    body = {
        "id": event_id,
        "object": "event",
        "event": name,
        "call_id": "call_1",
        "created_at": "2026-12-02T15:00:09+00:00",
        "data": data,
    }
    head = f"id: {event_id}\n" if event_id else ""
    return f"{head}event: {name}\ndata: {json.dumps(body)}\n\n"


STATUS = frame("1-1", "call.status", status="in_progress")
SAID = frame("1-2", "transcript", role="assistant", text="Hello, how can I help?")
HEARD = frame("1-3", "transcript", role="user", text="Is my order shipped?")
ENDED = frame(None, "call.ended", status="completed", disconnect_reason="user")


def stream(*frames: str) -> httpx.Response:
    return httpx.Response(200, content="".join(frames).encode(), headers=SSE)


class Dropping(httpx.SyncByteStream, httpx.AsyncByteStream):
    """A body that sends some frames, then loses the connection."""

    def __init__(self, *frames: str) -> None:
        self._data = "".join(frames).encode()

    def __iter__(self) -> Iterator[bytes]:
        yield self._data
        raise httpx.ReadError("connection reset")

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield self._data
        raise httpx.ReadError("connection reset")


def dropping(*frames: str) -> httpx.Response:
    return httpx.Response(200, stream=Dropping(*frames), headers=SSE)


def error(status: int, code: str) -> httpx.Response:
    body = {"error": {"code": code, "message": code, "status": status, "request_id": "req_e"}}
    return httpx.Response(status, json=body)


def last_ids(route: respx.Route) -> list[str | None]:
    return [c.request.headers.get("last-event-id") for c in route.calls]


def names(events: list[CallEvent]) -> list[str | None]:
    return [e.event for e in events]


# -- reading ---------------------------------------------------------------------------


def test_events_are_parsed_in_order_and_the_stream_stops_at_call_ended(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    after_the_end = frame("1-9", "transcript", role="assistant", text="never read")
    route = mock_api.get(PATH).mock(
        return_value=stream(STATUS, ": keep-alive\n\n", SAID, ENDED, after_the_end)
    )
    events = client.calls.events("call_1")
    assert isinstance(events, SyncStream)
    received = list(events)
    assert names(received) == ["call.status", "transcript", "call.ended"]
    assert all(isinstance(e, CallEvent) for e in received)
    assert received[1].data == {"role": "assistant", "text": "Hello, how can I help?"}
    assert received[2].id is None
    assert events.ended is True
    assert events.last_event_id == "1-2"  # call.ended has no id of its own
    assert events.request_id == "req_s"
    assert route.call_count == 1
    assert list(events) == []  # read once


def test_the_request_asks_for_an_event_stream(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get(PATH).mock(return_value=stream(ENDED))
    list(client.calls.events("call_1"))
    list(client.calls.events("call_1", last_event_id="1-5"))
    first, second = (c.request for c in route.calls)
    assert first.headers["accept"] == "text/event-stream"
    assert "last-event-id" not in first.headers
    assert "idempotency-key" not in first.headers
    assert second.headers["last-event-id"] == "1-5"


def test_the_sse_framing_rules(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    # Data on several lines is joined with newlines; CRLF line ends; no space after the
    # colon; a "retry" field and unknown fields are ignored; an id with NUL is ignored.
    body = json.dumps({"object": "event", "event": "agent.state", "data": {"state": "x"}})
    head, tail = body[:20], body[20:]
    raw = (
        "retry: 3000\r\n"
        "id:2-1\r\n"
        f"data:{head}\r\n"
        f"data:{tail}\r\n"
        "foo: bar\r\n"
        "\r\n"
        "id: 2-\x002\n"
        f"data: {json.dumps({'event': 'call.ended'})}\n"
        "\n"
    )
    mock_api.get(PATH).mock(return_value=httpx.Response(200, content=raw.encode(), headers=SSE))
    events = client.calls.events("call_1")
    received = list(events)
    assert names(received) == ["agent.state", "call.ended"]
    assert received[0].data == {"state": "x"}
    assert events.last_event_id == "2-1"


def test_unknown_event_fields_are_kept(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    body = {"id": "1-1", "event": "call.ended", "data": {}, "region": "eu"}
    mock_api.get(PATH).mock(return_value=stream(f"id: 1-1\ndata: {json.dumps(body)}\n\n"))
    (event,) = list(client.calls.events("call_1"))
    assert event.to_dict()["region"] == "eu"


@pytest.mark.parametrize("data", ["not json", "[1, 2]", '{"id": 5}'])
def test_an_event_that_is_not_an_event_is_an_error(
    data: str, client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get(PATH).mock(return_value=stream(STATUS, f"data: {data}\n\n"))
    events = client.calls.events("call_1")
    with pytest.raises(nexavoxa.APIResponseValidationError, match="event from"):
        list(events)


def test_an_answer_that_is_not_an_event_stream_is_an_error(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get(PATH).mock(return_value=httpx.Response(200, json={"object": "call"}))
    with pytest.raises(nexavoxa.APIResponseValidationError, match="not an event stream"):
        client.calls.events("call_1")


# -- errors when connecting ------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "code", "exc"),
    [
        (404, "not_found", nexavoxa.NotFoundError),
        (409, "call_not_live", nexavoxa.ConflictError),
        (403, "insufficient_scope", nexavoxa.PermissionDeniedError),
    ],
)
def test_the_first_connection_raises_at_once(
    status: int,
    code: str,
    exc: type[nexavoxa.APIError],
    client: NexaVoxa,
    mock_api: respx.MockRouter,
) -> None:
    # Opened by the call itself: a call that is not yours, or is over, raises right there.
    route = mock_api.get(PATH).mock(return_value=error(status, code))
    with pytest.raises(exc) as raised:
        client.calls.events("call_1")
    assert raised.value.code == code
    assert route.call_count == 1


def test_the_first_connection_is_retried_like_a_read(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get(PATH).mock(
        side_effect=[error(503, "unavailable"), httpx.ConnectError("refused"), stream(ENDED)]
    )
    assert names(list(client.calls.events("call_1"))) == ["call.ended"]
    assert route.call_count == 3


@pytest.mark.parametrize("value", ["", "   ", "1-1\n", "1-1\r\nX-Evil: 1", "é"])
def test_a_bad_last_event_id_is_refused_before_sending(
    value: str, client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get(PATH).mock(return_value=stream(ENDED))
    with pytest.raises(ValueError, match="last_event_id"):
        client.calls.events("call_1", last_event_id=value)
    assert route.call_count == 0


def test_a_last_event_id_that_is_not_a_str_is_refused(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get(PATH).mock(return_value=stream(ENDED))
    with pytest.raises(TypeError, match="last_event_id must be a str"):
        client.calls.events("call_1", last_event_id=12)  # type: ignore[arg-type]
    assert route.call_count == 0


# -- resuming ---------------------------------------------------------------------------


def test_a_stream_closed_before_call_ended_resumes_after_the_last_event(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The API closes every stream after an hour; the next one carries on from 1-2.
    route = mock_api.get(PATH).mock(side_effect=[stream(STATUS, SAID), stream(HEARD, ENDED)])
    events = client.calls.events("call_1")
    received = list(events)
    assert names(received) == ["call.status", "transcript", "transcript", "call.ended"]
    assert last_ids(route) == [None, "1-2"]
    assert events.last_event_id == "1-3"
    assert len(clock.sleeps) == 1


def test_a_dropped_connection_resumes_after_the_last_event(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get(PATH).mock(side_effect=[dropping(STATUS), stream(SAID, ENDED)])
    assert names(list(client.calls.events("call_1"))) == [
        "call.status",
        "transcript",
        "call.ended",
    ]
    assert last_ids(route) == [None, "1-1"]


def test_resuming_starts_from_the_callers_last_event_id(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get(PATH).mock(side_effect=[stream(), stream(HEARD, ENDED)])
    assert names(list(client.calls.events("call_1", last_event_id="1-2"))) == [
        "transcript",
        "call.ended",
    ]
    assert last_ids(route) == ["1-2", "1-2"]


def test_call_not_live_on_resuming_ends_the_stream_quietly(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The call ended while the stream was away and every event was already sent.
    route = mock_api.get(PATH).mock(side_effect=[stream(STATUS), error(409, "call_not_live")])
    events = client.calls.events("call_1")
    assert names(list(events)) == ["call.status"]
    assert events.ended is False
    assert route.call_count == 2


def test_another_error_on_resuming_is_raised(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    mock_api.get(PATH).mock(side_effect=[stream(STATUS), error(404, "not_found")])
    events = client.calls.events("call_1")
    with pytest.raises(nexavoxa.NotFoundError):
        list(events)
    assert events.last_event_id == "1-1"


def test_a_stream_that_keeps_closing_without_events_gives_up(
    mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    client = make_client(clock, max_retries=2)
    route = mock_api.get(PATH).mock(side_effect=[stream(STATUS), stream(), stream(), stream()])
    events = client.calls.events("call_1")
    with pytest.raises(nexavoxa.APIConnectionError, match=r"last_event_id=stream\.last_event_id"):
        list(events)
    assert route.call_count == 3  # the stream, then two resumptions in a row with nothing
    assert last_ids(route) == [None, "1-1", "1-1"]
    assert clock.sleeps == sorted(clock.sleeps)
    assert len(clock.sleeps) == 2
    client.close()


def test_a_connection_that_keeps_dropping_raises_the_drop(
    mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    client = make_client(clock, max_retries=1)
    route = mock_api.get(PATH).mock(side_effect=[dropping(STATUS), dropping()])
    events = client.calls.events("call_1")
    with pytest.raises(nexavoxa.APIConnectionError) as raised:
        list(events)
    assert isinstance(raised.value.__cause__, httpx.ReadError)
    assert route.call_count == 2
    client.close()


def test_new_events_reset_the_count_of_resumptions(
    mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    client = make_client(clock, max_retries=1)
    route = mock_api.get(PATH).mock(
        side_effect=[stream(STATUS), stream(SAID), dropping(HEARD), stream(ENDED)]
    )
    assert len(list(client.calls.events("call_1"))) == 4
    assert last_ids(route) == [None, "1-1", "1-2", "1-3"]
    client.close()


def test_request_options_max_retries_bounds_the_resumptions(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get(PATH).mock(side_effect=[stream(STATUS), stream()])
    events = client.calls.events("call_1", request_options={"max_retries": 0})
    with pytest.raises(nexavoxa.APIConnectionError):
        list(events)
    assert route.call_count == 1


# -- closing ---------------------------------------------------------------------------


def test_closing_early_stops_without_resuming(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get(PATH).mock(return_value=stream(STATUS, SAID, ENDED))
    with client.calls.events("call_1") as events:
        for event in events:
            assert event.event == "call.status"
            break
    assert list(events) == []
    assert route.call_count == 1
    assert repr(events) == "SyncStream(last_event_id='1-1', ended=False)"


def test_close_closes_the_connection(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    response = stream(STATUS, ENDED)
    mock_api.get(PATH).mock(return_value=response)
    events = client.calls.events("call_1")
    events.close()
    assert response.is_closed
    assert list(events) == []


# -- async -----------------------------------------------------------------------------


async def test_async_events_are_read_with_async_for(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get(PATH).mock(return_value=stream(STATUS, ": keep-alive\n\n", SAID, ENDED))
    events = async_client.calls.events("call_1")
    assert isinstance(events, AsyncStream)
    assert route.call_count == 0  # nothing is sent until the stream is iterated
    received = [event async for event in events]
    assert names(received) == ["call.status", "transcript", "call.ended"]
    assert events.ended is True
    assert events.last_event_id == "1-2"
    assert route.calls.last.request.headers["accept"] == "text/event-stream"


async def test_async_a_dropped_connection_resumes(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get(PATH).mock(side_effect=[dropping(STATUS), stream(), stream(SAID, ENDED)])
    received = [event async for event in async_client.calls.events("call_1")]
    assert names(received) == ["call.status", "transcript", "call.ended"]
    assert last_ids(route) == [None, "1-1", "1-1"]
    assert len(clock.sleeps) == 2


async def test_async_call_not_live_on_resuming_ends_quietly(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    mock_api.get(PATH).mock(side_effect=[stream(STATUS), error(409, "call_not_live")])
    events = async_client.calls.events("call_1")
    assert [e.event async for e in events] == ["call.status"]
    assert events.ended is False


async def test_async_first_connection_errors_raise_when_iterated(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get(PATH).mock(return_value=error(409, "call_not_live"))
    events = async_client.calls.events("call_1")
    with pytest.raises(nexavoxa.ConflictError) as raised:
        async for _ in events:
            pass
    assert raised.value.code == "call_not_live"


async def test_async_with_connects_and_closes(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    response = stream(STATUS, SAID, ENDED)
    route = mock_api.get(PATH).mock(return_value=response)
    async with async_client.calls.events("call_1", last_event_id="1-0") as events:
        assert route.call_count == 1
        async for event in events:
            assert event.event == "call.status"
            break
    assert response.is_closed
    assert [e async for e in events] == []
    assert route.call_count == 1
    assert last_ids(route) == ["1-0"]


async def test_async_gives_up_like_the_sync_stream(
    mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    client = make_async_client(clock, max_retries=1)
    route = mock_api.get(PATH).mock(side_effect=[stream(STATUS), stream()])
    with pytest.raises(nexavoxa.APIConnectionError, match="could not be resumed"):
        _ = [e async for e in client.calls.events("call_1")]
    assert route.call_count == 2
    await client.close()


def test_async_ids_are_checked_where_they_are_passed(async_client: AsyncNexaVoxa) -> None:
    with pytest.raises(ValueError, match="last_event_id"):
        async_client.calls.events("call_1", last_event_id="")
    with pytest.raises(ValueError, match="must not be empty"):
        async_client.calls.events("")
