"""Every exception the library raises.

All of them derive from :class:`NexaVoxaError`. An error the API answered with is an
:class:`APIError` (or one of its subclasses, chosen by HTTP status) and carries the API's
stable ``code``. Branch on ``code``, not on ``message``: the message is for people and
may change.

Network trouble is separate: :class:`APIConnectionError` when the API could not be
reached, and its subclass :class:`APITimeoutError` when it did not answer in time. A
success whose body is not what this version expects is an
:class:`APIResponseValidationError`.

Invalid arguments raise the standard ``ValueError`` or ``TypeError`` before anything is
sent, and a file that can't be read for an upload raises the ``OSError`` from opening it.
"""

from __future__ import annotations

from typing import Any

import httpx

__all__ = [
    "APIConnectionError",
    "APIError",
    "APIResponseValidationError",
    "APITimeoutError",
    "AuthenticationError",
    "BadRequestError",
    "ConflictError",
    "InsufficientBalanceError",
    "InternalServerError",
    "NexaVoxaError",
    "NotFoundError",
    "PermissionDeniedError",
    "RateLimitError",
    "UnprocessableEntityError",
    "WebhookVerificationError",
]


class NexaVoxaError(Exception):
    """The base class of every exception this library raises."""


class APIError(NexaVoxaError):
    """The API answered with an error.

    Attributes:
        status_code: The HTTP status, e.g. ``404``.
        code: The API's machine-readable code, e.g. ``"not_found"`` or
            ``"insufficient_scope"``. Stable: branch on it. ``None`` only when the
            response did not carry the API's error envelope (a proxy's error page).
        message: What went wrong, in plain words.
        request_id: The request's id (``req_...``). Quote it to support.
        errors: One dict per field or item at fault (``{"field": ..., "message": ...}``),
            for ``validation_error``, ``missing_variables`` and ``in_use``. Empty otherwise.
        body: The parsed JSON body, or the raw text when it was not JSON.
        response: The :class:`httpx.Response`.
        headers: The response headers.
    """

    status_code: int
    code: str | None
    message: str
    request_id: str | None
    errors: list[dict[str, Any]]
    body: object
    response: httpx.Response

    def __init__(
        self,
        message: str,
        *,
        response: httpx.Response,
        body: object = None,
        code: str | None = None,
        request_id: str | None = None,
        errors: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.response = response
        self.status_code = response.status_code
        self.body = body
        self.code = code
        self.request_id = request_id
        self.errors = list(errors or [])

    @property
    def status(self) -> int:
        """The HTTP status (the same as ``status_code``)."""
        return self.status_code

    @property
    def headers(self) -> httpx.Headers:
        return self.response.headers

    def __str__(self) -> str:
        parts = [f"{self.status_code}"]
        if self.code:
            parts.append(self.code)
        text = f"[{' '.join(parts)}] {self.message}"
        if self.request_id:
            text += f" (request_id: {self.request_id})"
        return text


class BadRequestError(APIError):
    """400: the request can't be used as sent (e.g. a ``starting_after`` that is not yours)."""


class AuthenticationError(APIError):
    """401: no API key, or a wrong, revoked or expired one."""


class InsufficientBalanceError(APIError):
    """402: the balance that pays for this is empty. Top up, then retry."""


class PermissionDeniedError(APIError):
    """403: the key lacks the scope (``insufficient_scope``) or the account may not do this."""


class NotFoundError(APIError):
    """404: nothing with that id is yours."""


class ConflictError(APIError):
    """409: the object is not in a state that allows this (``conflict``, ``in_use``, ...).

    ``code`` ``idempotency_result_unknown``: a request with the same Idempotency-Key failed
    in a way that may have taken effect (a 500, 502, or no answer), and nothing ran this
    time. Check whether it happened; if it did not, send it again with a new key.
    """


class UnprocessableEntityError(APIError):
    """422: a field is missing or wrong. ``errors`` lists each one."""


class RateLimitError(APIError):
    """429: too many requests (``rate_limited``) or calls at once (``concurrency_limit``)."""

    @property
    def retry_after(self) -> float | None:
        """Seconds the API asked to wait, from the ``Retry-After`` header."""
        from ._retry import parse_retry_after

        return parse_retry_after(self.response.headers)


class InternalServerError(APIError):
    """5xx: something failed on the API's side or at a provider it depends on.

    On a write (POST, PATCH) it is raised, not retried: the write may have been carried
    out. A retry with the same Idempotency-Key would get 409 ``idempotency_result_unknown``:
    check whether it happened, then send it again with a new key if it did not.
    """


class APIConnectionError(NexaVoxaError):
    """The API could not be reached, or the connection broke before an answer came."""

    request: httpx.Request | None

    def __init__(
        self, message: str = "Connection error.", *, request: httpx.Request | None = None
    ) -> None:
        super().__init__(message)
        self.request = request


class APITimeoutError(APIConnectionError):
    """The API did not answer within the timeout."""

    def __init__(self, *, request: httpx.Request | None = None) -> None:
        super().__init__("Request timed out.", request=request)


class APIResponseValidationError(NexaVoxaError):
    """The API answered with success, but the body is not what this version expects.

    For example a body that is not JSON (a proxy's page), or a field of an unexpected
    type. The request itself went through: do not simply send a write again.

    Attributes:
        status_code: The HTTP status of the answer.
        request_id: The ``X-Request-Id`` of the answer. Quote it to support.
        body: The parsed JSON body, or the raw text when it was not JSON.
        response: The :class:`httpx.Response`.
    """

    status_code: int
    request_id: str | None
    body: object
    response: httpx.Response

    def __init__(self, message: str, *, response: httpx.Response, body: object = None) -> None:
        super().__init__(message)
        self.message = message
        self.response = response
        self.status_code = response.status_code
        self.request_id = response.headers.get("x-request-id")
        self.body = body

    def __str__(self) -> str:
        text = f"[{self.status_code}] {self.message}"
        if self.request_id:
            text += f" (request_id: {self.request_id})"
        return text


class WebhookVerificationError(NexaVoxaError):
    """A webhook delivery's signature is missing, wrong or too old, or its body is not JSON.

    Also raised when the ``tolerance`` passed is not a finite number of seconds, 0 or more.
    """


_STATUS_ERRORS: dict[int, type[APIError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    402: InsufficientBalanceError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: UnprocessableEntityError,
    429: RateLimitError,
}


def error_class_for(status_code: int) -> type[APIError]:
    if status_code >= 500:
        return InternalServerError
    return _STATUS_ERRORS.get(status_code, APIError)
