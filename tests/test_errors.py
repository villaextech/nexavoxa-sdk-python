"""API errors become typed exceptions carrying the API's code, message and request id."""

from __future__ import annotations

import httpx
import pytest
import respx

import nexavoxa
from nexavoxa import AsyncNexaVoxa, NexaVoxa

from .conftest import FakeClock, make_client


@pytest.fixture
def no_retry_client(clock: FakeClock) -> NexaVoxa:
    return make_client(clock, max_retries=0)


@pytest.mark.parametrize(
    ("status", "exc"),
    [
        (400, nexavoxa.BadRequestError),
        (401, nexavoxa.AuthenticationError),
        (402, nexavoxa.InsufficientBalanceError),
        (403, nexavoxa.PermissionDeniedError),
        (404, nexavoxa.NotFoundError),
        (409, nexavoxa.ConflictError),
        (411, nexavoxa.APIError),
        (413, nexavoxa.APIError),
        (415, nexavoxa.APIError),
        (422, nexavoxa.UnprocessableEntityError),
        (429, nexavoxa.RateLimitError),
        (500, nexavoxa.InternalServerError),
        (502, nexavoxa.InternalServerError),
        (503, nexavoxa.InternalServerError),
    ],
)
def test_status_maps_to_class(
    status: int, exc: type[nexavoxa.APIError], no_retry_client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(
            status,
            json={
                "error": {
                    "code": "some_code",
                    "message": "Nope.",
                    "status": status,
                    "request_id": "req_1",
                },
                "detail": "Nope.",
            },
        )
    )
    with pytest.raises(exc) as info:
        no_retry_client.agents.get(42)
    error = info.value
    assert type(error) is exc
    assert isinstance(error, nexavoxa.APIError)
    assert isinstance(error, nexavoxa.NexaVoxaError)
    assert error.status_code == status
    assert error.status == status
    assert error.code == "some_code"
    assert error.message == "Nope."
    assert error.request_id == "req_1"


def test_validation_error_lists_fields(
    no_retry_client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    body = {
        "error": {
            "code": "validation_error",
            "message": "Field required",
            "status": 422,
            "request_id": "req_2",
            "errors": [
                {"field": "to", "message": "Field required"},
                {"field": "contacts.3.to", "message": "Not E.164"},
            ],
        },
        "detail": "Field required",
    }
    mock_api.post("/v1/calls").mock(return_value=httpx.Response(422, json=body))
    with pytest.raises(nexavoxa.UnprocessableEntityError) as info:
        no_retry_client.calls.create(agent_id=42, to="nope")
    assert [e["field"] for e in info.value.errors] == ["to", "contacts.3.to"]
    assert info.value.body == body
    assert str(info.value) == "[422 validation_error] Field required (request_id: req_2)"


def test_request_id_falls_back_to_the_header(
    no_retry_client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get("/v1/calls/call_x").mock(
        return_value=httpx.Response(
            404,
            json={
                "error": {"code": "not_found", "message": "No call.", "status": 404},
                "detail": "No call.",
            },
            headers={"X-Request-Id": "req_from_header"},
        )
    )
    with pytest.raises(nexavoxa.NotFoundError) as info:
        no_retry_client.calls.get("call_x")
    assert info.value.request_id == "req_from_header"
    assert info.value.headers["x-request-id"] == "req_from_header"


def test_old_detail_only_body(no_retry_client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(403, json={"detail": "Not allowed"})
    )
    with pytest.raises(nexavoxa.PermissionDeniedError) as info:
        no_retry_client.agents.get(42)
    assert info.value.message == "Not allowed"
    assert info.value.code is None


def test_non_json_error_body(no_retry_client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(
            502, text="<html>Bad gateway</html>", headers={"Content-Type": "text/html"}
        )
    )
    with pytest.raises(nexavoxa.InternalServerError) as info:
        no_retry_client.agents.get(42)
    assert info.value.code is None
    assert info.value.body == "<html>Bad gateway</html>"
    assert info.value.message == "HTTP 502: Bad gateway"


def test_a_proxy_html_page_becomes_a_short_text_message(
    no_retry_client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    page = (
        "<!DOCTYPE html><html><head><title>502 Bad Gateway</title>"
        "<style>body { color: red; }</style><script>var x = '<b>';</script></head>"
        "<body><h1>Bad Gateway</h1><p>The proxy &amp; the server disagree.</p>"
        + "<p>filler text</p>" * 200
        + "</body></html>"
    )
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(502, text=page, headers={"Content-Type": "text/html"})
    )
    with pytest.raises(nexavoxa.InternalServerError) as info:
        no_retry_client.agents.get(42)
    message = info.value.message
    assert message.startswith("HTTP 502: 502 Bad Gateway Bad Gateway The proxy & the server")
    assert len(message) <= len("HTTP 502: ") + 200
    assert "<" not in message
    assert "color" not in message
    assert "var x" not in message
    assert info.value.body == page  # the raw page stays available


def test_empty_error_body(no_retry_client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(500))
    with pytest.raises(nexavoxa.InternalServerError) as info:
        no_retry_client.agents.get(42)
    assert info.value.message == "HTTP 500"


def test_rate_limit_error_reads_retry_after(
    no_retry_client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(
            429,
            json={"error": {"code": "rate_limited", "message": "Slow down", "status": 429}},
            headers={"Retry-After": "14", "X-RateLimit-Limit": "120"},
        )
    )
    with pytest.raises(nexavoxa.RateLimitError) as info:
        no_retry_client.agents.get(42)
    assert info.value.retry_after == 14.0
    assert info.value.headers["x-ratelimit-limit"] == "120"


def test_success_body_that_is_not_json(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(200, text="oops", headers={"X-Request-Id": "req_nj"})
    )
    with pytest.raises(nexavoxa.APIResponseValidationError, match="not JSON") as info:
        client.agents.get(42)
    assert info.value.status_code == 200
    assert info.value.request_id == "req_nj"
    assert info.value.body == "oops"


def test_success_body_that_is_not_an_object(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=[1, 2]))
    with pytest.raises(nexavoxa.APIResponseValidationError, match="JSON object"):
        client.agents.get(42)


def test_a_body_that_does_not_match_the_model(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(
            200, json={"id": "not-a-number"}, headers={"X-Request-Id": "req_bad"}
        )
    )
    with pytest.raises(nexavoxa.APIResponseValidationError) as info:
        client.agents.get(42)
    error = info.value
    assert isinstance(error, nexavoxa.NexaVoxaError)
    assert error.status_code == 200
    assert error.request_id == "req_bad"
    assert error.body == {"id": "not-a-number"}
    assert "Agent" in str(error)
    assert "id" in str(error)
    assert "req_bad" in str(error)
    assert error.__cause__ is not None  # the pydantic error, for detail


def test_a_list_item_that_does_not_match_the_model(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get("/v1/calls").mock(
        return_value=httpx.Response(200, json={"object": "list", "data": [{"status": "x"}]})
    )
    with pytest.raises(nexavoxa.APIResponseValidationError, match="Call"):
        client.calls.list()


async def test_async_body_that_does_not_match_the_model(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json={"id": None}))
    with pytest.raises(nexavoxa.APIResponseValidationError):
        await async_client.agents.get(42)


def test_connection_error_types() -> None:
    assert issubclass(nexavoxa.APITimeoutError, nexavoxa.APIConnectionError)
    assert issubclass(nexavoxa.APIConnectionError, nexavoxa.NexaVoxaError)
    assert not issubclass(nexavoxa.APIConnectionError, nexavoxa.APIError)
    assert issubclass(nexavoxa.WebhookVerificationError, nexavoxa.NexaVoxaError)
    assert issubclass(nexavoxa.APIResponseValidationError, nexavoxa.NexaVoxaError)
    assert not issubclass(nexavoxa.APIResponseValidationError, nexavoxa.APIError)
    assert nexavoxa.errors.APIResponseValidationError is nexavoxa.APIResponseValidationError
