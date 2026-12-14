"""Client configuration: key, base URL, headers, timeouts, options and lifecycle."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

import nexavoxa
from nexavoxa import NOT_GIVEN, AsyncNexaVoxa, NexaVoxa

from .conftest import API_KEY, BASE_URL

AGENT = {"id": 42, "object": "agent"}


def test_api_key_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXAVOXA_API_KEY", "nxa_test_from_env_000")
    client = NexaVoxa()
    assert client.api_key == "nxa_test_from_env_000"
    assert client.is_sandbox is True


def test_argument_wins_over_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXAVOXA_API_KEY", "nxa_test_env")
    assert NexaVoxa(api_key="nxa_live_arg").api_key == "nxa_live_arg"


@pytest.mark.parametrize("key", [None, "", "   "])
def test_missing_api_key_is_a_clear_error(key: str | None) -> None:
    with pytest.raises(nexavoxa.NexaVoxaError, match="NEXAVOXA_API_KEY"):
        NexaVoxa(api_key=key)
    with pytest.raises(nexavoxa.NexaVoxaError, match="NEXAVOXA_API_KEY"):
        AsyncNexaVoxa(api_key=key)


@pytest.mark.parametrize(
    ("key", "sandbox"),
    [("nxa_test_abc", True), ("nxa_abc", False), ("nxa_live_abc", False), ("nxa_tes", False)],
)
def test_is_sandbox(key: str, sandbox: bool) -> None:
    assert NexaVoxa(api_key=key).is_sandbox is sandbox


def test_base_url_default_env_and_argument(monkeypatch: pytest.MonkeyPatch) -> None:
    assert NexaVoxa(api_key="nxa_test_x").base_url == "https://api.nexavoxa.com"
    monkeypatch.setenv("NEXAVOXA_BASE_URL", "http://localhost:8003/")
    assert NexaVoxa(api_key="nxa_test_x").base_url == "http://localhost:8003"
    assert NexaVoxa(api_key="nxa_test_x", base_url="https://x.test").base_url == "https://x.test"


def test_bad_base_url() -> None:
    with pytest.raises(nexavoxa.NexaVoxaError, match="https://"):
        NexaVoxa(api_key="nxa_test_x", base_url="api.nexavoxa.com")


@pytest.mark.parametrize(
    "url",
    [
        "https://api.nexavoxa.com",
        "https://api.example.com:8443/",
        "http://localhost:8003",
        "http://127.0.0.1:8000/",
        "http://[::1]:8000",
        "HTTP://LOCALHOST:8003",
    ],
)
def test_allowed_base_urls(url: str) -> None:
    assert NexaVoxa(api_key="nxa_test_x", base_url=url).base_url == url.rstrip("/")


@pytest.mark.parametrize(
    "url",
    [
        "http://api.nexavoxa.com",  # plain http to a real host would send the key in clear
        "http://192.168.1.10:8003",
        "http://localhost.example.com",
        "ftp://api.nexavoxa.com",
        "https://",
        "https://api.nexavoxa.com?x=1",
        "https://api.nexavoxa.com#frag",
        "http://[::1",
    ],
)
def test_refused_base_urls(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    message = r"https:// URL; http:// is allowed only for localhost, 127\.0\.0\.1 and \[::1\]"
    with pytest.raises(nexavoxa.NexaVoxaError, match=message):
        NexaVoxa(api_key="nxa_test_x", base_url=url)
    monkeypatch.setenv("NEXAVOXA_BASE_URL", url)
    with pytest.raises(nexavoxa.NexaVoxaError, match=message):
        AsyncNexaVoxa(api_key="nxa_test_x")


def test_negative_max_retries() -> None:
    with pytest.raises(ValueError, match="max_retries"):
        NexaVoxa(api_key="nxa_test_x", max_retries=-1)


@pytest.mark.parametrize(
    "url",
    [
        "https://user@api.nexavoxa.com",
        "https://user:hunter2@api.nexavoxa.com",
        "https://:hunter2@api.nexavoxa.com/",
        "http://user:hunter2@localhost:8003",
        "https://user:hunter2@[::1",  # unreadable by urlsplit: still not echoed
    ],
)
def test_base_url_with_a_password_is_refused_and_not_echoed(
    url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for make in (
        lambda: NexaVoxa(api_key="nxa_test_x", base_url=url),
        lambda: AsyncNexaVoxa(api_key="nxa_test_x", base_url=url),
    ):
        with pytest.raises(nexavoxa.NexaVoxaError, match="user name or password") as caught:
            make()
        assert "hunter2" not in str(caught.value)
        assert url not in str(caught.value)
    monkeypatch.setenv("NEXAVOXA_BASE_URL", url)
    with pytest.raises(nexavoxa.NexaVoxaError, match="user name or password"):
        NexaVoxa(api_key="nxa_test_x")


def test_an_at_sign_after_the_host_is_allowed() -> None:
    url = "https://api.example.com/proxy/@team"
    assert NexaVoxa(api_key="nxa_test_x", base_url=url).base_url == url


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        ("nxa_test_supersecretvalue_123456", "nxa_test_****"),
        ("nxa_supersecretvalue_123456", "nxa_****"),
        ("nxa_ab", "nxa_****"),
        ("abc", "nxa_****"),
    ],
)
def test_repr_shows_only_the_key_prefix(key: str, shown: str) -> None:
    for client in (NexaVoxa(api_key=key), AsyncNexaVoxa(api_key=key)):
        text = repr(client)
        assert f"api_key={shown!r}" in text
        assert "supersecret" not in text
        assert key not in text


def test_default_and_custom_headers(mock_api: respx.MockRouter) -> None:
    client = NexaVoxa(api_key=API_KEY, base_url=BASE_URL, default_headers={"X-Partner": "acme"})
    route = mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    client.agents.get(42)
    headers = route.calls.last.request.headers
    assert headers["user-agent"] == f"nexavoxa-python/{nexavoxa.__version__}"
    assert headers["authorization"] == f"Bearer {API_KEY}"
    assert headers["accept"] == "application/json"
    assert headers["x-partner"] == "acme"


def test_request_options(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.patch("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    client.agents.update(
        42,
        name="New",
        request_options={
            "extra_headers": {"X-Trace": "t1"},
            "extra_query": {"debug": True},
            "extra_body": {"future_field": 1},
            "timeout": 5.0,
        },
    )
    request = route.calls.last.request
    assert request.headers["x-trace"] == "t1"
    assert request.url.params["debug"] == "true"
    assert json.loads(request.content) == {"name": "New", "future_field": 1}
    assert request.extensions["timeout"] == httpx.Timeout(5.0).as_dict()


def test_default_timeout_is_sixty_seconds(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    client.agents.get(42)
    assert route.calls.last.request.extensions["timeout"] == httpx.Timeout(60.0).as_dict()


NO_TIMEOUT = httpx.Timeout(None).as_dict()


@pytest.mark.parametrize("value", [None, float("inf")])
def test_client_timeout_none_or_infinite_means_no_timeout(
    value: float | None, mock_api: respx.MockRouter
) -> None:
    client = NexaVoxa(api_key=API_KEY, base_url=BASE_URL, timeout=value)
    assert client.timeout is None
    route = mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    client.agents.get(42)
    assert route.calls.last.request.extensions["timeout"] == NO_TIMEOUT
    client.close()


async def test_async_client_timeout_none_means_no_timeout(mock_api: respx.MockRouter) -> None:
    async with AsyncNexaVoxa(api_key=API_KEY, base_url=BASE_URL, timeout=None) as client:
        route = mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
        await client.agents.get(42)
        assert route.calls.last.request.extensions["timeout"] == NO_TIMEOUT


def test_request_timeout_none_means_no_timeout(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    client.agents.get(42, request_options={"timeout": None})
    assert route.calls.last.request.extensions["timeout"] == NO_TIMEOUT


def test_an_httpx_timeout_is_kept(mock_api: respx.MockRouter) -> None:
    timeout = httpx.Timeout(30.0, connect=5.0)
    client = NexaVoxa(api_key=API_KEY, base_url=BASE_URL, timeout=timeout)
    route = mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    client.agents.get(42)
    assert route.calls.last.request.extensions["timeout"] == timeout.as_dict()


@pytest.mark.parametrize("value", [-1, float("nan")])
def test_negative_or_nan_timeout_is_refused(value: float) -> None:
    with pytest.raises(ValueError, match="timeout"):
        NexaVoxa(api_key="nxa_test_x", timeout=value)


@pytest.mark.parametrize("value", ["60", True])
def test_timeout_must_be_a_number(value: object) -> None:
    with pytest.raises(TypeError, match="timeout"):
        NexaVoxa(api_key="nxa_test_x", timeout=value)  # type: ignore[arg-type]


def test_a_bad_per_request_timeout_is_refused_before_sending(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    with pytest.raises(ValueError, match="timeout"):
        client.agents.get(42, request_options={"timeout": -5})
    assert route.call_count == 0


def test_not_given_is_left_out_and_none_is_null(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.patch("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
    client.agents.update(42, knowledge_base_id=None, name=NOT_GIVEN)
    assert json.loads(route.calls.last.request.content) == {"knowledge_base_id": None}


def test_post_without_body_sends_nothing(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.post("/v1/campaigns/7/start").mock(
        return_value=httpx.Response(200, json={"id": 7})
    )
    client.campaigns.start(7)
    request = route.calls.last.request
    assert request.content == b""
    assert "content-type" not in request.headers


def test_context_manager_closes_its_own_client() -> None:
    with NexaVoxa(api_key="nxa_test_x") as client:
        http = client._http  # pyright: ignore[reportPrivateUsage]
        assert not http.is_closed
    assert http.is_closed


def test_a_passed_in_http_client_is_left_open(mock_api: respx.MockRouter) -> None:
    http = httpx.Client()
    with NexaVoxa(api_key=API_KEY, base_url=BASE_URL, http_client=http) as client:
        mock_api.get("/v1/agents/42").mock(return_value=httpx.Response(200, json=AGENT))
        assert client.agents.get(42).id == 42
    assert not http.is_closed
    http.close()


async def test_async_context_manager_closes() -> None:
    async with AsyncNexaVoxa(api_key="nxa_test_x") as client:
        http = client._http  # pyright: ignore[reportPrivateUsage]
        assert not http.is_closed
    assert http.is_closed


def test_page_and_model_request_ids(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/agents/42").mock(
        return_value=httpx.Response(200, json=AGENT, headers={"X-Request-Id": "req_abc"})
    )
    assert client.agents.get(42).request_id == "req_abc"


def test_custom_http_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.test/v1/billing/balance"
        return httpx.Response(200, json={"object": "balance", "balance_cents": 125})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = NexaVoxa(api_key="nxa_test_x", base_url="https://api.test", http_client=http)
    assert client.billing.balance().balance_cents == 125
