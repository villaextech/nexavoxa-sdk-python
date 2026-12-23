"""The retry policy, backoff and Retry-After, with a fake clock (nothing really sleeps).

Reads and deletes are retried after connection errors, timeouts, 408, 429 and 5xx. Writes
are retried only when the API refused them before acting (429, 503, 409
``idempotency_in_progress``), never received them, or (keyed, at most 1 MiB) timed out.
A 500, 502 or 504 on a write is raised. ``calls.create_browser``: never-sent and 429 only.
A 409 ``idempotency_result_unknown`` (the API cannot tell whether a keyed write happened) is
never retried, on any method.
"""

from __future__ import annotations

import email.utils

import httpx
import pytest
import respx

import nexavoxa
from nexavoxa import AsyncNexaVoxa, NexaVoxa

from .conftest import FakeClock, make_async_client, make_client

CALL = {"id": "call_1", "object": "call", "status": "queued"}
AGENT = {"id": 42, "object": "agent"}
DOC = {"id": "big", "object": "kb_document", "status": "pending"}
ONE_MIB = 1024 * 1024


def error(status: int, code: str, *, headers: dict[str, str] | None = None) -> httpx.Response:
    body = {
        "error": {
            "code": code,
            "message": f"{code} happened",
            "status": status,
            "request_id": "req_e",
        },
        "detail": f"{code} happened",
    }
    return httpx.Response(status, json=body, headers=headers or {})


def keys_of(route: respx.Route) -> list[str]:
    return [c.request.headers["idempotency-key"] for c in route.calls]


# -- reads and deletes ----------------------------------------------------------


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
def test_a_read_is_retried_on(
    status: int, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/agents/42").mock(
        side_effect=[error(status, "x"), httpx.Response(200, json=AGENT)]
    )
    assert client.agents.get(42).id == 42
    assert route.call_count == 2
    assert clock.sleeps == [0.5]


@pytest.mark.parametrize(
    "exc", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow"), httpx.ReadError("reset")]
)
def test_a_read_is_retried_after_a_connection_problem(
    exc: Exception, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/agents/42").mock(side_effect=[exc, httpx.Response(200, json=AGENT)])
    assert client.agents.get(42).id == 42
    assert route.call_count == 2


def test_a_delete_is_retried_like_a_read(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.delete("/v1/agents/42").mock(
        side_effect=[httpx.ReadTimeout("slow"), error(500, "internal_error"), httpx.Response(204)]
    )
    client.agents.delete(42)
    assert route.call_count == 3


def test_a_delete_whose_answer_was_lost_can_raise_not_found(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The first DELETE worked but its answer never came; the retry finds nothing left.
    mock_api.delete("/v1/agents/42").mock(
        side_effect=[httpx.ReadTimeout("slow"), error(404, "not_found")]
    )
    with pytest.raises(nexavoxa.NotFoundError):
        client.agents.delete(42)


def test_connection_errors_are_retried_then_raised(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/agents/42").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(nexavoxa.APIConnectionError) as info:
        client.agents.get(42)
    assert not isinstance(info.value, nexavoxa.APITimeoutError)
    assert route.call_count == 3
    assert clock.sleeps == [0.5, 1.0]


# -- writes ---------------------------------------------------------------------


@pytest.mark.parametrize("status", [500, 502, 504])
def test_a_5xx_on_a_write_is_raised_not_retried(
    status: int, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The API does not store a 5xx under the key: a retry would run the write again.
    route = mock_api.post("/v1/calls").mock(return_value=error(status, "internal_error"))
    with pytest.raises(nexavoxa.InternalServerError):
        client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 1
    assert clock.sleeps == []


def test_a_5xx_on_a_patch_is_raised_not_retried(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.patch("/v1/agents/42").mock(return_value=error(502, "upstream_error"))
    with pytest.raises(nexavoxa.InternalServerError):
        client.agents.update(42, name="New")
    assert route.call_count == 1


@pytest.mark.parametrize(("status", "code"), [(429, "rate_limited"), (503, "unavailable")])
def test_a_write_refused_before_acting_is_retried_with_the_same_key(
    status: int, code: str, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(
        side_effect=[error(status, code), error(status, code), httpx.Response(202, json=CALL)]
    )
    assert client.calls.create(agent_id=42, to="+14155550100").id == "call_1"
    assert route.call_count == 3
    assert len(set(keys_of(route))) == 1
    bodies = {c.request.content for c in route.calls}
    assert len(bodies) == 1
    assert clock.sleeps == [0.5, 1.0]


def test_the_callers_key_is_sent_on_every_retry(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(
        side_effect=[error(503, "unavailable"), httpx.Response(202, json=CALL)]
    )
    client.calls.create(agent_id=42, to="+14155550100", idempotency_key="my-key")
    assert keys_of(route) == ["my-key", "my-key"]


def test_409_idempotency_in_progress_is_retried(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(
        side_effect=[
            error(409, "idempotency_in_progress", headers={"Retry-After": "1"}),
            httpx.Response(202, json=CALL, headers={"Idempotent-Replayed": "true"}),
        ]
    )
    client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 2
    assert clock.sleeps == [1.0]
    assert len(set(keys_of(route))) == 1


def test_409_idempotency_result_unknown_is_raised_not_retried(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The first try under this key failed with a 500 or 502, or its answer was lost: the API
    # cannot say whether the call was placed, so the SDK must not guess either.
    route = mock_api.post("/v1/calls").mock(return_value=error(409, "idempotency_result_unknown"))
    with pytest.raises(nexavoxa.ConflictError) as raised:
        client.calls.create(agent_id=42, to="+14155550100")
    assert raised.value.code == "idempotency_result_unknown"
    assert raised.value.status_code == 409
    assert raised.value.request_id == "req_e"
    assert route.call_count == 1
    assert clock.sleeps == []


def test_a_replay_after_a_timeout_can_end_in_idempotency_result_unknown(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The replay by key is answered with the 409, which is raised: no third try.
    route = mock_api.post("/v1/calls/call_1/transfer").mock(
        side_effect=[httpx.ReadTimeout("slow"), error(409, "idempotency_result_unknown")]
    )
    with pytest.raises(nexavoxa.ConflictError) as raised:
        client.calls.transfer("call_1", to="+14155550199")
    assert raised.value.code == "idempotency_result_unknown"
    assert route.call_count == 2
    assert len(set(keys_of(route))) == 1


@pytest.mark.parametrize("code", ["idempotency_result_unknown", "call_not_live", "conflict"])
def test_a_409_on_a_read_is_not_retried(
    code: str, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/calls/call_1").mock(return_value=error(409, code))
    with pytest.raises(nexavoxa.ConflictError):
        client.calls.get("call_1")
    assert route.call_count == 1


def test_a_live_call_command_that_timed_out_at_the_agent_is_raised(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # 504 agent_timeout: the API frees the key, so you may send it again with the same key;
    # the SDK leaves that to you, as with every 5xx on a write.
    route = mock_api.post("/v1/calls/call_1/say").mock(return_value=error(504, "agent_timeout"))
    with pytest.raises(nexavoxa.APIError) as raised:
        client.calls.say("call_1", text="One moment.")
    assert raised.value.code == "agent_timeout"
    assert route.call_count == 1


def test_a_408_on_a_write_is_not_retried(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=httpx.Response(408))
    with pytest.raises(nexavoxa.APIError):
        client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 1


@pytest.mark.parametrize(
    ("status", "code", "exc"),
    [
        (400, "bad_request", nexavoxa.BadRequestError),
        (401, "unauthorized", nexavoxa.AuthenticationError),
        (402, "insufficient_balance", nexavoxa.InsufficientBalanceError),
        (403, "insufficient_scope", nexavoxa.PermissionDeniedError),
        (404, "not_found", nexavoxa.NotFoundError),
        (409, "conflict", nexavoxa.ConflictError),
        (422, "validation_error", nexavoxa.UnprocessableEntityError),
        (422, "idempotency_key_reused", nexavoxa.UnprocessableEntityError),
    ],
)
def test_no_retry_on_other_4xx(
    status: int,
    code: str,
    exc: type[Exception],
    client: NexaVoxa,
    mock_api: respx.MockRouter,
    clock: FakeClock,
) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=error(status, code))
    with pytest.raises(exc):
        client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 1
    assert clock.sleeps == []


@pytest.mark.parametrize(
    "exc",
    [httpx.ConnectError("refused"), httpx.ConnectTimeout("slow"), httpx.PoolTimeout("busy")],
)
def test_a_write_that_never_left_is_retried(
    exc: Exception, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(side_effect=[exc, httpx.Response(202, json=CALL)])
    assert client.calls.create(agent_id=42, to="+14155550100").id == "call_1"
    assert route.call_count == 2
    assert len(set(keys_of(route))) == 1


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ReadTimeout("slow"),
        httpx.WriteTimeout("slow"),
        httpx.ReadError("reset"),
        httpx.RemoteProtocolError("closed"),
    ],
)
def test_a_keyed_write_that_may_have_arrived_is_replayed_by_key(
    exc: Exception, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The API answers the repeat from its record under the key: no second call.
    route = mock_api.post("/v1/calls").mock(side_effect=[exc, httpx.Response(202, json=CALL)])
    assert client.calls.create(agent_id=42, to="+14155550100").id == "call_1"
    assert route.call_count == 2
    assert len(set(keys_of(route))) == 1
    assert route.calls[0].request.content == route.calls[1].request.content


def test_timeouts_on_a_keyed_write_are_bounded(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(nexavoxa.APITimeoutError):
        client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 3


def _big_upload(client: NexaVoxa) -> None:
    client.knowledge_bases.documents.upload(
        "kb_1", b"x" * (ONE_MIB + 1), filename="big.txt", idempotency_key="big-1"
    )


UPLOAD = "/v1/knowledge-bases/kb_1/documents/upload"


def test_a_write_over_1_mib_is_not_replayed_after_a_timeout(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    # The API gives a body over 1 MiB no idempotency: a repeat could store it twice.
    route = mock_api.post(UPLOAD).mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(nexavoxa.APITimeoutError):
        _big_upload(client)
    assert route.call_count == 1
    assert clock.sleeps == []


@pytest.mark.parametrize(
    "first",
    [
        httpx.ConnectError("refused"),
        error(429, "rate_limited"),
        error(503, "unavailable"),
    ],
)
def test_a_write_over_1_mib_is_retried_when_refused_or_never_sent(
    first: Exception | httpx.Response,
    client: NexaVoxa,
    mock_api: respx.MockRouter,
    clock: FakeClock,
) -> None:
    route = mock_api.post(UPLOAD).mock(side_effect=[first, httpx.Response(202, json=DOC)])
    _big_upload(client)
    assert route.call_count == 2


def test_a_body_of_exactly_1_mib_is_still_replayable(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.patch("/v1/agents/42").mock(
        side_effect=[httpx.ReadTimeout("slow"), httpx.Response(200, json=AGENT)]
    )
    # A JSON body of exactly 1 MiB: {"instructions":"xxx..."}.
    filler = ONE_MIB - len('{"instructions":""}')
    client.agents.update(42, instructions="x" * filler)
    assert len(route.calls[0].request.content) == ONE_MIB
    assert route.call_count == 2


# -- Retry-After ----------------------------------------------------------------


def test_retry_after_seconds_is_honoured(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    mock_api.get("/v1/agents/42").mock(
        side_effect=[
            error(429, "rate_limited", headers={"Retry-After": "7"}),
            httpx.Response(200, json=AGENT),
        ]
    )
    client.agents.get(42)
    assert clock.sleeps == [7.0]


def test_retry_after_http_date_is_honoured(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    when = email.utils.formatdate(clock.now + 12, usegmt=True)
    mock_api.get("/v1/agents/42").mock(
        side_effect=[
            error(503, "unavailable", headers={"Retry-After": when}),
            httpx.Response(200, json=AGENT),
        ]
    )
    client.agents.get(42)
    assert len(clock.sleeps) == 1
    assert 11.0 <= clock.sleeps[0] <= 12.0


def test_retry_after_of_exactly_the_cap_is_waited_for(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    mock_api.get("/v1/agents/42").mock(
        side_effect=[
            error(429, "rate_limited", headers={"Retry-After": "60"}),
            httpx.Response(200, json=AGENT),
        ]
    )
    client.agents.get(42)
    assert clock.sleeps == [60.0]


@pytest.mark.parametrize("method", ["get", "post"])
def test_retry_after_above_the_cap_raises_at_once(
    method: str, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    answer = error(429, "rate_limited", headers={"Retry-After": "120"})
    if method == "get":
        route = mock_api.get("/v1/agents/42").mock(return_value=answer)
        call = lambda: client.agents.get(42)  # noqa: E731
    else:
        route = mock_api.post("/v1/calls").mock(return_value=answer)
        call = lambda: client.calls.create(agent_id=42, to="+14155550100")  # noqa: E731
    with pytest.raises(nexavoxa.RateLimitError) as info:
        call()
    assert route.call_count == 1
    assert clock.sleeps == []
    assert info.value.retry_after == 120.0


def test_retry_after_above_the_cap_on_a_503_raises_at_once(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/agents/42").mock(
        return_value=error(503, "unavailable", headers={"Retry-After": "3600"})
    )
    with pytest.raises(nexavoxa.InternalServerError):
        client.agents.get(42)
    assert route.call_count == 1


def test_unparseable_retry_after_falls_back_to_backoff(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    mock_api.get("/v1/agents/42").mock(
        side_effect=[
            error(429, "rate_limited", headers={"Retry-After": "soon"}),
            httpx.Response(200, json=AGENT),
        ]
    )
    client.agents.get(42)
    assert clock.sleeps == [0.5]


# -- bounds and backoff -----------------------------------------------------------


def test_retries_are_bounded(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(
        return_value=error(429, "concurrency_limit", headers={"Retry-After": "1"})
    )
    with pytest.raises(nexavoxa.RateLimitError) as info:
        client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 3  # the first attempt and max_retries=2 more
    assert clock.sleeps == [1.0, 1.0]
    assert info.value.code == "concurrency_limit"
    assert info.value.retry_after == 1.0


def test_backoff_grows_and_is_capped(mock_api: respx.MockRouter, clock: FakeClock) -> None:
    client = make_client(clock, max_retries=6)
    mock_api.get("/v1/agents/42").mock(return_value=error(500, "internal_error"))
    with pytest.raises(nexavoxa.InternalServerError):
        client.agents.get(42)
    assert clock.sleeps == [0.5, 1.0, 2.0, 4.0, 8.0, 8.0]


def test_jitter_shortens_the_wait_by_at_most_a_quarter(
    mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    client = make_client(clock)
    client._random = lambda: 1.0  # pyright: ignore[reportPrivateUsage]
    mock_api.get("/v1/agents/42").mock(
        side_effect=[error(500, "internal_error"), httpx.Response(200, json=AGENT)]
    )
    client.agents.get(42)
    assert clock.sleeps == [0.375]


def test_max_retries_zero(mock_api: respx.MockRouter, clock: FakeClock) -> None:
    client = make_client(clock, max_retries=0)
    route = mock_api.get("/v1/agents/42").mock(return_value=error(503, "unavailable"))
    with pytest.raises(nexavoxa.InternalServerError):
        client.agents.get(42)
    assert route.call_count == 1


def test_per_request_max_retries(
    client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/agents/42").mock(return_value=error(503, "unavailable"))
    with pytest.raises(nexavoxa.InternalServerError):
        client.agents.get(42, request_options={"max_retries": 4})
    assert route.call_count == 5


# -- the caller's Idempotency-Key ---------------------------------------------------


@pytest.mark.parametrize("key", ["", "   ", "\t", "clé-1", "key\r\nX-Evil: 1", "naïve"])
def test_an_unusable_idempotency_key_is_refused_before_sending(
    key: str, client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=httpx.Response(202, json=CALL))
    with pytest.raises(ValueError, match="idempotency_key"):
        client.calls.create(agent_id=42, to="+14155550100", idempotency_key=key)
    assert route.call_count == 0


def test_an_unusable_key_in_extra_headers_is_refused(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=httpx.Response(202, json=CALL))
    with pytest.raises(ValueError, match="idempotency_key"):
        client.calls.create(
            agent_id=42,
            to="+14155550100",
            request_options={"extra_headers": {"idempotency-key": " "}},
        )
    assert route.call_count == 0


def test_a_key_in_extra_headers_replaces_the_generated_one(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=httpx.Response(202, json=CALL))
    client.calls.create(
        agent_id=42, to="+14155550100", request_options={"extra_headers": {"IDEMPOTENCY-KEY": "k1"}}
    )
    request = route.calls.last.request
    assert request.headers.get_list("idempotency-key") == ["k1"]


# -- the browser call (no key) ----------------------------------------------------


class TestBrowserCallIsNotReplayed:
    """POST /v1/calls/web/browser takes no Idempotency-Key: a replay could start two calls."""

    @pytest.mark.parametrize(
        "exc", [httpx.ReadTimeout("x"), httpx.ReadError("reset"), httpx.WriteTimeout("x")]
    )
    def test_a_request_that_may_have_arrived_is_not_retried(
        self, exc: Exception, client: NexaVoxa, mock_api: respx.MockRouter
    ) -> None:
        route = mock_api.post("/v1/calls/web/browser").mock(side_effect=exc)
        with pytest.raises(nexavoxa.APIConnectionError):
            client.calls.create_browser(public_key="pk_x")
        assert route.call_count == 1

    @pytest.mark.parametrize("status", [500, 502, 503, 504])
    def test_5xx_is_not_retried(
        self, status: int, client: NexaVoxa, mock_api: respx.MockRouter
    ) -> None:
        route = mock_api.post("/v1/calls/web/browser").mock(
            return_value=error(status, "upstream_error")
        )
        with pytest.raises(nexavoxa.InternalServerError):
            client.calls.create_browser(public_key="pk_x")
        assert route.call_count == 1

    def test_connect_error_is_retried(self, client: NexaVoxa, mock_api: respx.MockRouter) -> None:
        # The request never left, so trying again is safe.
        route = mock_api.post("/v1/calls/web/browser").mock(
            side_effect=[httpx.ConnectError("refused"), httpx.Response(201, json={"id": "call_9"})]
        )
        assert client.calls.create_browser(public_key="pk_x").id == "call_9"
        assert route.call_count == 2

    def test_429_is_retried(
        self, client: NexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
    ) -> None:
        route = mock_api.post("/v1/calls/web/browser").mock(
            side_effect=[
                error(429, "rate_limited", headers={"Retry-After": "2"}),
                httpx.Response(201, json={"id": "call_9"}),
            ]
        )
        client.calls.create_browser(public_key="pk_x")
        assert route.call_count == 2
        assert clock.sleeps == [2.0]


# -- async ------------------------------------------------------------------------


async def test_async_retries_with_the_same_key(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(
        side_effect=[
            error(429, "rate_limited", headers={"Retry-After": "3"}),
            httpx.ConnectError("reset"),
            httpx.Response(202, json=CALL),
        ]
    )
    call = await async_client.calls.create(agent_id=42, to="+14155550100")
    assert call.id == "call_1"
    assert clock.sleeps == [3.0, 1.0]
    assert len(set(keys_of(route))) == 1


async def test_async_5xx_on_a_write_is_not_retried(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=error(500, "internal_error"))
    with pytest.raises(nexavoxa.InternalServerError):
        await async_client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 1


async def test_async_409_idempotency_result_unknown_is_not_retried(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/messages").mock(
        side_effect=[httpx.ReadTimeout("slow"), error(409, "idempotency_result_unknown")]
    )
    with pytest.raises(nexavoxa.ConflictError) as raised:
        await async_client.messages.send(to="+14155550123", body="Hi")
    assert raised.value.code == "idempotency_result_unknown"
    assert route.call_count == 2
    assert len(set(keys_of(route))) == 1


async def test_async_keyed_write_timeout_is_replayed(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.post("/v1/calls").mock(
        side_effect=[httpx.ReadTimeout("slow"), httpx.Response(202, json=CALL)]
    )
    await async_client.calls.create(agent_id=42, to="+14155550100")
    assert route.call_count == 2
    assert len(set(keys_of(route))) == 1


async def test_async_retry_after_above_the_cap_raises(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/agents/42").mock(
        return_value=error(429, "rate_limited", headers={"Retry-After": "120"})
    )
    with pytest.raises(nexavoxa.RateLimitError):
        await async_client.agents.get(42)
    assert route.call_count == 1
    assert clock.sleeps == []


async def test_async_retries_are_bounded(mock_api: respx.MockRouter, clock: FakeClock) -> None:
    client = make_async_client(clock, max_retries=1)
    route = mock_api.get("/v1/agents/42").mock(return_value=error(500, "internal_error"))
    with pytest.raises(nexavoxa.InternalServerError):
        await client.agents.get(42)
    assert route.call_count == 2
    await client.close()


async def test_async_no_retry_on_400(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter, clock: FakeClock
) -> None:
    route = mock_api.get("/v1/calls").mock(return_value=error(400, "bad_request"))
    with pytest.raises(nexavoxa.BadRequestError):
        await async_client.calls.list(starting_after="call_nope")
    assert route.call_count == 1
    assert clock.sleeps == []
