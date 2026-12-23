"""The HTTP layer shared by every resource: building, sending, retrying and parsing."""

from __future__ import annotations

import asyncio
import html
import json
import math
import os
import random
import re
import time
import uuid
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TYPE_CHECKING, Any, TypeVar, cast
from urllib.parse import quote, urlencode, urlsplit

import httpx
from pydantic import ValidationError

from ._constants import (
    API_KEY_ENV,
    BASE_URL_ENV,
    DEFAULT_BASE_URL,
    DEFAULT_MAX_RETRIES,
    IDEMPOTENCY_HEADER,
    LAST_EVENT_ID_HEADER,
    MAX_IDEMPOTENT_BODY_BYTES,
    REQUEST_ID_HEADER,
    SANDBOX_KEY_PREFIX,
    USER_AGENT,
)
from ._registry import Operation, operation
from ._retry import (
    RequestKind,
    retry_after_too_long,
    retry_delay,
    should_retry_exception,
    should_retry_response,
)
from ._types import NotGiven, RequestOptions
from .errors import (
    APIConnectionError,
    APIError,
    APIResponseValidationError,
    APITimeoutError,
    NexaVoxaError,
    error_class_for,
)
from .models import NexaVoxaModel
from .pagination import AsyncPage, AsyncPaginator, SyncPage
from .streaming import AsyncStream, SyncStream

if TYPE_CHECKING:
    from ._client import AsyncNexaVoxa, NexaVoxa

M = TypeVar("M", bound=NexaVoxaModel)

_NO_BODY = object()

# http:// is accepted only for these hosts (a local API under development).
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

# An error answer that is not the API's JSON (a proxy's HTML page) is cut to this many
# characters of text for the exception's message.
_MAX_ERROR_TEXT = 200
_SCRIPT_OR_STYLE = re.compile(r"<(script|style)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]*>")


def _strip_not_given(values: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in values.items() if not isinstance(v, NotGiven)}


def _json_default(value: Any) -> Any:
    """JSON for what ``json`` can't encode itself: mappings, sequences, dates, models."""
    if isinstance(value, NexaVoxaModel):
        return value.to_dict()
    if isinstance(value, Mapping):
        return dict(cast("Mapping[Any, Any]", value))
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (Sequence, AbstractSet)) and not isinstance(value, (str, bytes)):
        return list(cast("Iterable[Any]", value))
    msg = f"Can't send a {type(value).__name__} as JSON."
    raise TypeError(msg)


def encode_json(fields: Mapping[str, Any]) -> bytes:
    return json.dumps(
        fields, separators=(",", ":"), ensure_ascii=False, default=_json_default
    ).encode("utf-8")


def _query_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _encode_query(query: Mapping[str, Any]) -> str:
    # Built by hand so that every reserved character is percent-encoded: the API reads
    # a "+" in a query value (an E.164 number) only when it is sent as %2B.
    pairs = [
        (key, _query_value(value))
        for key, value in query.items()
        if value is not None and not isinstance(value, NotGiven)
    ]
    return urlencode(pairs, quote_via=quote, safe="")


def _path(op: Operation, params: Mapping[str, Any]) -> str:
    values: dict[str, str] = {}
    for name, value in params.items():
        text = "" if value is None else str(value)
        if not text.strip() or text in (".", ".."):
            # An empty id would turn GET /v1/calls/{id} into GET /v1/calls/ (another route).
            # "." and ".." are resolved by the URL itself, encoded or not: DELETE
            # .../documents/.. would be DELETE on the knowledge base.
            msg = f"{name} must not be empty, '.' or '..' (got {text!r})."
            raise ValueError(msg)
        values[name] = quote(text, safe="")
    return op.path.format(**values)


def check_idempotency_key(key: object) -> str:
    """The caller's Idempotency-Key, refused before sending when it can't work."""
    if not isinstance(key, str):
        msg = f"idempotency_key must be a str, not {type(key).__name__}."
        raise TypeError(msg)
    if not key.strip():
        msg = "idempotency_key must not be blank."
        raise ValueError(msg)
    if not all(" " <= ch <= "~" for ch in key):
        msg = "idempotency_key must be printable ASCII (letters, digits, '-' and '_' are safest)."
        raise ValueError(msg)
    return key


def normalize_timeout(value: object) -> float | httpx.Timeout | None:
    """A timeout as httpx takes it: seconds, an ``httpx.Timeout``, or None for no timeout."""
    if value is None or isinstance(value, httpx.Timeout):
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"timeout must be a number of seconds, an httpx.Timeout or None, not {value!r}."
        raise TypeError(msg)
    seconds = float(value)
    if math.isnan(seconds) or seconds < 0:
        msg = f"timeout must be 0 seconds or more, or None for no timeout (got {value!r})."
        raise ValueError(msg)
    return None if math.isinf(seconds) else seconds


def _check_base_url(base_url: str) -> str:
    base_url = base_url.strip().rstrip("/")
    if _has_user_info(base_url):
        # Not echoed: the address holds a password.
        msg = (
            "base_url must not hold a user name or password (user:password@host); the API key "
            "is the only credential. The address is not shown here, to keep the password out "
            "of logs."
        )
        raise NexaVoxaError(msg)
    try:
        parts = urlsplit(base_url)
        host = parts.hostname
    except ValueError:
        parts, host = None, None
    secure = parts is not None and parts.scheme == "https"
    local = parts is not None and parts.scheme == "http" and host in _LOCAL_HOSTS
    if parts is None or not host or not (secure or local) or parts.query or parts.fragment:
        msg = (
            "base_url must be an https:// URL; http:// is allowed only for localhost, "
            f"127.0.0.1 and [::1] (got {base_url!r})."
        )
        raise NexaVoxaError(msg)
    return base_url


def _has_user_info(url: str) -> bool:
    """Whether the address has a user name or password before its host.

    Checked on the text too, so an address urlsplit cannot read is not echoed with a password
    in it either.
    """
    start = url.find("//")
    for char in url[start + 2 if start >= 0 else 0 :]:
        if char == "@":
            return True
        if char in "/?#\\":
            break  # the end of the host part
    try:
        parts = urlsplit(url)
        return parts.username is not None or parts.password is not None
    except ValueError:
        return False


def _text_message(status: int, text: str) -> str:
    """``HTTP <status>`` plus the start of a non-JSON body's text, tags stripped."""
    text = _SCRIPT_OR_STYLE.sub(" ", text)
    text = _TAG.sub(" ", text)
    text = " ".join(html.unescape(text).split())[:_MAX_ERROR_TEXT].rstrip()
    return f"HTTP {status}: {text}" if text else f"HTTP {status}"


def _validation_message(response: httpx.Response, what: str, exc: ValidationError) -> str:
    first = exc.errors()[0] if exc.errors() else None
    where = ""
    if first is not None:
        loc = ".".join(str(part) for part in first["loc"])
        where = f" ({loc}: {first['msg']})" if loc else f" ({first['msg']})"
    request = response.request
    return (
        f"The answer to {request.method} {request.url.path} does not match {what}{where}. "
        "Upgrade the library, or report it with the request id."
    )


@dataclass
class PreparedRequest:
    """Everything about one request that stays the same across its retries."""

    op: Operation
    path: str
    query: dict[str, Any] = field(default_factory=lambda: {})
    content: bytes | None = None
    content_type: str | None = None
    headers: dict[str, str] = field(default_factory=lambda: {})
    timeout: float | httpx.Timeout | NotGiven | None = field(default_factory=NotGiven)
    max_retries: int | None = None

    @property
    def kind(self) -> RequestKind:
        """Which retry rules apply (see ``_retry``)."""
        if self.op.method in ("GET", "DELETE"):
            return "read"
        if not self.op.auth:
            return "unauthenticated_write"
        return "write"

    @property
    def keyed(self) -> bool:
        """Whether the API keeps this write's answer under an Idempotency-Key."""
        return self.op.auth and bool(self.headers.get(IDEMPOTENCY_HEADER, "").strip())

    @property
    def replayable(self) -> bool:
        """Whether the API answers a repeat from its record: a key, and at most 1 MiB."""
        return self.keyed and len(self.content or b"") <= MAX_IDEMPOTENT_BODY_BYTES


class BaseClient:
    api_key: str
    base_url: str
    max_retries: int
    timeout: float | httpx.Timeout | None

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str | None,
        timeout: float | httpx.Timeout | None,
        max_retries: int | None,
        default_headers: Mapping[str, str] | None,
    ) -> None:
        if api_key is None:
            api_key = os.environ.get(API_KEY_ENV)
        if not api_key or not api_key.strip():
            msg = (
                f"No API key. Pass api_key=... or set the {API_KEY_ENV} environment variable. "
                "Make one in Dashboard > Developers (an nxa_test_ key is a free sandbox)."
            )
            raise NexaVoxaError(msg)
        self.api_key = api_key.strip()

        if base_url is None:
            base_url = os.environ.get(BASE_URL_ENV) or DEFAULT_BASE_URL
        self.base_url = _check_base_url(base_url)

        # None means no timeout at all, as in request_options.
        self.timeout = normalize_timeout(timeout)
        self.max_retries = DEFAULT_MAX_RETRIES if max_retries is None else max_retries
        if self.max_retries < 0:
            msg = "max_retries must be 0 or more."
            raise ValueError(msg)
        self._custom_headers: dict[str, str] = dict(default_headers or {})

        # Swappable for tests (a fake clock and no jitter).
        self._sleep: Callable[[float], Any] = time.sleep
        self._random: Callable[[], float] = random.random
        self._now: Callable[[], float] = time.time

    @property
    def is_sandbox(self) -> bool:
        """Whether the key is a sandbox key (``nxa_test_``): simulated calls, no charges."""
        return self.api_key.startswith(SANDBOX_KEY_PREFIX)

    def __repr__(self) -> str:
        prefix = SANDBOX_KEY_PREFIX if self.is_sandbox else "nxa_"
        return f"{type(self).__name__}(base_url={self.base_url!r}, api_key={prefix + '****'!r})"

    # -- building -----------------------------------------------------------

    def _default_headers(self, *, auth: bool) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if auth:
            headers["Authorization"] = f"Bearer {self.api_key}"
        headers.update(self._custom_headers)
        return headers

    def _prepare(
        self,
        op_name: str,
        *,
        path_params: Mapping[str, Any] | None = None,
        query: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | object = _NO_BODY,
        content: bytes | None = None,
        content_type: str | None = None,
        headers: Mapping[str, str] | None = None,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PreparedRequest:
        op = operation(op_name)
        options: RequestOptions = request_options or {}
        all_query: dict[str, Any] = dict(query or {})
        all_query.update(options.get("extra_query") or {})

        if body is not _NO_BODY or options.get("extra_body"):
            fields = (
                _strip_not_given(cast("Mapping[str, Any]", body)) if body is not _NO_BODY else {}
            )
            fields.update(options.get("extra_body") or {})
            # Serialised once: every retry sends the same bytes, which the API's
            # Idempotency-Key check compares.
            content = encode_json(fields)
            content_type = "application/json"

        all_headers: dict[str, str] = dict(headers or {})
        if op.idempotent:
            all_headers[IDEMPOTENCY_HEADER] = (
                str(uuid.uuid4())
                if idempotency_key is None
                else check_idempotency_key(idempotency_key)
            )
        for name, value in (options.get("extra_headers") or {}).items():
            if name.lower() == IDEMPOTENCY_HEADER.lower():
                # One Idempotency-Key header, whatever the letter case it was given in.
                all_headers[IDEMPOTENCY_HEADER] = check_idempotency_key(value)
            else:
                all_headers[name] = value

        prepared = PreparedRequest(
            op=op,
            path=_path(op, path_params or {}),
            query=all_query,
            content=content,
            content_type=content_type,
            headers=all_headers,
        )
        if "timeout" in options:
            prepared.timeout = normalize_timeout(options["timeout"])
        if "max_retries" in options:
            prepared.max_retries = options["max_retries"]
        return prepared

    def _url(self, prepared: PreparedRequest) -> str:
        url = self.base_url + prepared.path
        query = _encode_query(prepared.query)
        return f"{url}?{query}" if query else url

    def _headers(self, prepared: PreparedRequest) -> dict[str, str]:
        headers = self._default_headers(auth=prepared.op.auth)
        if prepared.content_type:
            headers["Content-Type"] = prepared.content_type
        headers.update(prepared.headers)
        return headers

    def _timeout(self, prepared: PreparedRequest) -> float | httpx.Timeout | None:
        if isinstance(prepared.timeout, NotGiven):
            return self.timeout
        return prepared.timeout

    def _max_retries(self, prepared: PreparedRequest) -> int:
        return self.max_retries if prepared.max_retries is None else prepared.max_retries

    # -- reading ------------------------------------------------------------

    @staticmethod
    def _json(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError as e:
            msg = (
                f"The API answered {response.status_code} with a body that is not JSON "
                f"(Content-Type: {response.headers.get('content-type')!r})."
            )
            raise APIResponseValidationError(msg, response=response, body=response.text) from e

    @staticmethod
    def _check_event_stream(response: httpx.Response) -> httpx.Response:
        content_type = response.headers.get("content-type", "")
        if not content_type.startswith("text/event-stream"):
            response.read()
            msg = (
                f"The API answered {response.status_code} with {content_type!r}, not an "
                "event stream (text/event-stream)."
            )
            raise APIResponseValidationError(msg, response=response, body=response.text)
        return response

    @staticmethod
    def _make_status_error(response: httpx.Response) -> APIError:
        parsed: Any
        try:
            parsed = response.json()
        except ValueError:
            parsed = response.text
        body: object = parsed
        code: str | None = None
        message: str | None = None
        request_id: str | None = None
        errors: list[dict[str, Any]] = []
        if isinstance(parsed, dict):
            payload = cast("dict[str, Any]", parsed)
            error = payload.get("error")
            if isinstance(error, dict):
                err = cast("dict[str, Any]", error)
                code = err.get("code") if isinstance(err.get("code"), str) else None
                message = err.get("message") if isinstance(err.get("message"), str) else None
                request_id = (
                    err.get("request_id") if isinstance(err.get("request_id"), str) else None
                )
                raw_errors = err.get("errors")
                if isinstance(raw_errors, list):
                    errors = [
                        cast("dict[str, Any]", e)
                        for e in cast("list[Any]", raw_errors)
                        if isinstance(e, dict)
                    ]
            detail = payload.get("detail")
            if message is None and isinstance(detail, str):
                message = detail
        if message is None:
            message = _text_message(response.status_code, response.text)
        request_id = request_id or response.headers.get(REQUEST_ID_HEADER)
        cls = error_class_for(response.status_code)
        return cls(
            message,
            response=response,
            body=body,
            code=code,
            request_id=request_id,
            errors=errors,
        )

    def _parse(self, response: httpx.Response, cast_to: type[M]) -> M:
        data = self._json(response)
        if not isinstance(data, dict):
            path = response.request.url.path
            msg = f"Expected a JSON object from {path}, got {type(data).__name__}."
            raise APIResponseValidationError(msg, response=response, body=data)
        payload = cast("dict[str, Any]", data)
        try:
            result = cast_to.model_validate(payload)
        except ValidationError as e:
            msg = _validation_message(response, cast_to.__name__, e)
            raise APIResponseValidationError(msg, response=response, body=payload) from e
        result._request_id = response.headers.get(REQUEST_ID_HEADER)  # pyright: ignore[reportPrivateUsage]
        return result

    def _page_parts(
        self, response: httpx.Response, item: type[M]
    ) -> tuple[list[M], bool, dict[str, Any]]:
        data = self._json(response)
        if not isinstance(data, dict):
            msg = "Expected a list object."
            raise APIResponseValidationError(msg, response=response, body=data)
        raw = cast("dict[str, Any]", data)
        items_raw: object = raw.get("data") or []
        if not isinstance(items_raw, list):
            msg = "Expected a list object with a data array."
            raise APIResponseValidationError(msg, response=response, body=raw)
        try:
            items = [item.model_validate(entry) for entry in cast("list[Any]", items_raw)]
        except ValidationError as e:
            msg = _validation_message(response, f"a list of {item.__name__}", e)
            raise APIResponseValidationError(msg, response=response, body=raw) from e
        return items, bool(raw.get("has_more")), raw

    # -- retrying -------------------------------------------------------------

    @staticmethod
    def _retry_on_exception(prepared: PreparedRequest, exc: httpx.HTTPError) -> bool:
        return should_retry_exception(exc, kind=prepared.kind, replayable=prepared.replayable)

    def _retry_on_response(self, prepared: PreparedRequest, response: httpx.Response) -> bool:
        # A Retry-After longer than the client waits: raise now rather than retry early.
        return should_retry_response(response, kind=prepared.kind) and not retry_after_too_long(
            response.headers, now=self._now
        )

    def _delay(self, retries_done: int, response: httpx.Response | None) -> float:
        return retry_delay(
            retries_done,
            response.headers if response is not None else None,
            random=self._random,
            now=self._now,
        )

    @staticmethod
    def _connection_error(exc: httpx.HTTPError, request: httpx.Request) -> APIConnectionError:
        if isinstance(exc, httpx.TimeoutException):
            return APITimeoutError(request=request)
        return APIConnectionError(str(exc) or "Connection error.", request=request)


class SyncAPIClient(BaseClient):
    _http: httpx.Client

    def _send(self, prepared: PreparedRequest, *, stream: bool = False) -> httpx.Response:
        """Send with retries. ``stream``: return before the body is read (event streams)."""
        max_retries = self._max_retries(prepared)
        retries_done = 0
        while True:
            request = self._http.build_request(
                prepared.op.method,
                self._url(prepared),
                content=prepared.content,
                headers=self._headers(prepared),
                timeout=self._timeout(prepared),
            )
            try:
                response = self._http.send(request, stream=stream)
                if stream and not response.is_success:
                    response.read()
            except httpx.HTTPError as exc:
                if retries_done < max_retries and self._retry_on_exception(prepared, exc):
                    self._sleep(self._delay(retries_done, None))
                    retries_done += 1
                    continue
                raise self._connection_error(exc, request) from exc
            if response.is_success:
                return response
            if retries_done < max_retries and self._retry_on_response(prepared, response):
                response.close()
                self._sleep(self._delay(retries_done, response))
                retries_done += 1
                continue
            raise self._make_status_error(response)


class AsyncAPIClient(BaseClient):
    _http: httpx.AsyncClient

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._async_sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep

    async def _send(self, prepared: PreparedRequest, *, stream: bool = False) -> httpx.Response:
        """Send with retries. ``stream``: return before the body is read (event streams)."""
        max_retries = self._max_retries(prepared)
        retries_done = 0
        while True:
            request = self._http.build_request(
                prepared.op.method,
                self._url(prepared),
                content=prepared.content,
                headers=self._headers(prepared),
                timeout=self._timeout(prepared),
            )
            try:
                response = await self._http.send(request, stream=stream)
                if stream and not response.is_success:
                    await response.aread()
            except httpx.HTTPError as exc:
                if retries_done < max_retries and self._retry_on_exception(prepared, exc):
                    await self._async_sleep(self._delay(retries_done, None))
                    retries_done += 1
                    continue
                raise self._connection_error(exc, request) from exc
            if response.is_success:
                return response
            if retries_done < max_retries and self._retry_on_response(prepared, response):
                await response.aclose()
                await self._async_sleep(self._delay(retries_done, response))
                retries_done += 1
                continue
            raise self._make_status_error(response)


class SyncAPIResource:
    """Base of the sync client's resources."""

    def __init__(self, client: NexaVoxa) -> None:
        self._client = client

    def _request(self, op_name: str, cast_to: type[M], **kwargs: Any) -> M:
        prepared = self._client._prepare(op_name, **kwargs)  # pyright: ignore[reportPrivateUsage]
        response = self._client._send(prepared)  # pyright: ignore[reportPrivateUsage]
        return self._client._parse(response, cast_to)  # pyright: ignore[reportPrivateUsage]

    def _request_empty(self, op_name: str, **kwargs: Any) -> None:
        prepared = self._client._prepare(op_name, **kwargs)  # pyright: ignore[reportPrivateUsage]
        self._client._send(prepared)  # pyright: ignore[reportPrivateUsage]

    def _page(
        self,
        op_name: str,
        item: type[M],
        *,
        path_params: Mapping[str, Any] | None = None,
        query: Mapping[str, Any] | None = None,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[M]:
        client = self._client
        op = operation(op_name)
        base_query = {k: v for k, v in (query or {}).items() if k != "starting_after"}

        def fetch(starting_after: Any) -> SyncPage[M]:
            page_query = dict(base_query)
            if starting_after is not None and not isinstance(starting_after, NotGiven):
                page_query["starting_after"] = starting_after
            prepared = client._prepare(  # pyright: ignore[reportPrivateUsage]
                op_name,
                path_params=path_params,
                query=page_query,
                request_options=request_options,
            )
            response = client._send(prepared)  # pyright: ignore[reportPrivateUsage]
            items, has_more, raw = client._page_parts(response, item)  # pyright: ignore[reportPrivateUsage]
            return SyncPage(
                data=items,
                has_more=has_more,
                raw=raw,
                cursor_field=op.cursor,
                request_id=response.headers.get(REQUEST_ID_HEADER),
                fetch_page=fetch,
            )

        return fetch((query or {}).get("starting_after"))

    def _stream(
        self,
        op_name: str,
        item: type[M],
        *,
        path_params: Mapping[str, Any] | None = None,
        last_event_id: str | NotGiven | None = None,
        request_options: RequestOptions | None = None,
    ) -> SyncStream[M]:
        client = self._client

        def connect(after: str | None) -> httpx.Response:
            prepared = client._prepare(  # pyright: ignore[reportPrivateUsage]
                op_name,
                path_params=path_params,
                headers=_stream_headers(after),
                request_options=request_options,
            )
            response = client._send(prepared, stream=True)  # pyright: ignore[reportPrivateUsage]
            return client._check_event_stream(response)  # pyright: ignore[reportPrivateUsage]

        def pause(reconnects_done: int) -> None:
            client._sleep(client._delay(reconnects_done, None))  # pyright: ignore[reportPrivateUsage]

        return SyncStream(
            item=item,
            connect=connect,
            pause=pause,
            last_event_id=_first_event_id(last_event_id),
            max_reconnects=_max_reconnects(client, request_options),
            wrap_error=client._connection_error,  # pyright: ignore[reportPrivateUsage]
        )


class AsyncAPIResource:
    """Base of the async client's resources."""

    def __init__(self, client: AsyncNexaVoxa) -> None:
        self._client = client

    async def _request(self, op_name: str, cast_to: type[M], **kwargs: Any) -> M:
        prepared = self._client._prepare(op_name, **kwargs)  # pyright: ignore[reportPrivateUsage]
        response = await self._client._send(prepared)  # pyright: ignore[reportPrivateUsage]
        return self._client._parse(response, cast_to)  # pyright: ignore[reportPrivateUsage]

    async def _request_empty(self, op_name: str, **kwargs: Any) -> None:
        prepared = self._client._prepare(op_name, **kwargs)  # pyright: ignore[reportPrivateUsage]
        await self._client._send(prepared)  # pyright: ignore[reportPrivateUsage]

    def _page(
        self,
        op_name: str,
        item: type[M],
        *,
        path_params: Mapping[str, Any] | None = None,
        query: Mapping[str, Any] | None = None,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[M]:
        client = self._client
        op = operation(op_name)
        base_query = {k: v for k, v in (query or {}).items() if k != "starting_after"}
        # Checked now, not on the first await, so a bad id fails where it was passed.
        _path(op, path_params or {})

        async def fetch(starting_after: Any) -> AsyncPage[M]:
            page_query = dict(base_query)
            if starting_after is not None and not isinstance(starting_after, NotGiven):
                page_query["starting_after"] = starting_after
            prepared = client._prepare(  # pyright: ignore[reportPrivateUsage]
                op_name,
                path_params=path_params,
                query=page_query,
                request_options=request_options,
            )
            response = await client._send(prepared)  # pyright: ignore[reportPrivateUsage]
            items, has_more, raw = client._page_parts(response, item)  # pyright: ignore[reportPrivateUsage]
            return AsyncPage(
                data=items,
                has_more=has_more,
                raw=raw,
                cursor_field=op.cursor,
                request_id=response.headers.get(REQUEST_ID_HEADER),
                fetch_page=fetch,
            )

        first = (query or {}).get("starting_after")
        return AsyncPaginator(lambda: fetch(first))

    def _stream(
        self,
        op_name: str,
        item: type[M],
        *,
        path_params: Mapping[str, Any] | None = None,
        last_event_id: str | NotGiven | None = None,
        request_options: RequestOptions | None = None,
    ) -> AsyncStream[M]:
        client = self._client
        # Checked now, not on the first await, so a bad id fails where it was passed.
        _path(operation(op_name), path_params or {})

        async def connect(after: str | None) -> httpx.Response:
            prepared = client._prepare(  # pyright: ignore[reportPrivateUsage]
                op_name,
                path_params=path_params,
                headers=_stream_headers(after),
                request_options=request_options,
            )
            response = await client._send(prepared, stream=True)  # pyright: ignore[reportPrivateUsage]
            return client._check_event_stream(response)  # pyright: ignore[reportPrivateUsage]

        async def pause(reconnects_done: int) -> None:
            await client._async_sleep(client._delay(reconnects_done, None))  # pyright: ignore[reportPrivateUsage]

        return AsyncStream(
            item=item,
            connect=connect,
            pause=pause,
            last_event_id=_first_event_id(last_event_id),
            max_reconnects=_max_reconnects(client, request_options),
            wrap_error=client._connection_error,  # pyright: ignore[reportPrivateUsage]
        )


def _stream_headers(last_event_id: str | None) -> dict[str, str]:
    headers = {"Accept": "text/event-stream"}
    if last_event_id is not None:
        headers[LAST_EVENT_ID_HEADER] = last_event_id
    return headers


def _first_event_id(value: object) -> str | None:
    """The caller's ``last_event_id``, refused before sending when it can't be a header."""
    if value is None or isinstance(value, NotGiven):
        return None
    if not isinstance(value, str):
        msg = f"last_event_id must be a str, not {type(value).__name__}."
        raise TypeError(msg)
    if not value.strip() or not all(" " <= ch <= "~" for ch in value):
        msg = "last_event_id must be the id of an event the stream sent (printable ASCII)."
        raise ValueError(msg)
    return value


def _max_reconnects(client: BaseClient, request_options: RequestOptions | None) -> int:
    """How many times in a row a stream may reconnect without a new event."""
    options: RequestOptions = request_options or {}
    return options.get("max_retries", client.max_retries)
