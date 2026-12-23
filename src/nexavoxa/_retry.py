"""When to retry a request, and how long to wait first.

The policy, the same in every NexaVoxa SDK:

- Reads (GET) and deletes (DELETE) are retried after a connection error, a timeout, or a
  408, 429, 500, 502, 503 or 504. A DELETE whose first try succeeded but whose answer was
  lost is sent again, and that retry can raise ``NotFoundError``.
- Writes (POST, PATCH) carry an ``Idempotency-Key``. The API stores each write's answer
  under its key and replays it to a retry. A write refused before it did anything (401, 402,
  403, 429, a 503 sent before acting) frees the key, so a retry runs. A write that may have
  taken effect before it failed (a 500 or 502, or one whose answer never came) keeps the key
  for 24 hours: a retry with it gets 409 ``idempotency_result_unknown`` and nothing runs. A
  body over 1 MiB gets no idempotency at all. So a write is retried only:

  - when the API refused it before acting: 429, 503, or 409 ``idempotency_in_progress``
    (the first try with the same key is still running);
  - when it never reached the API (the connection could not be made);
  - after a timeout or a dropped connection, only when it carries a key and its body is
    at most 1 MiB, so that the API answers the retry from its record.

  A 500, 502 or 504 on a write is raised, not retried: the write may have happened. So is
  409 ``idempotency_result_unknown``: the caller checks whether it happened, and sends it
  again with a new key only if it did not. No other 409 is retried either.
- ``calls.create_browser`` cannot carry a key: it is retried only when it never reached
  the API, or on 429.
- A ``Retry-After`` longer than ``MAX_RETRY_AFTER`` is not waited for: the error is raised
  at once (a :class:`~nexavoxa.RateLimitError` carries ``retry_after``).
"""

from __future__ import annotations

import email.utils
import json
import math
import time
from collections.abc import Callable, Mapping
from typing import Literal

import httpx

from ._constants import INITIAL_RETRY_DELAY, MAX_RETRY_AFTER, MAX_RETRY_DELAY

RequestKind = Literal["read", "write", "unauthenticated_write"]
"""``read``: GET and DELETE. ``write``: an authenticated POST or PATCH (it carries an
Idempotency-Key). ``unauthenticated_write``: ``calls.create_browser``, which cannot."""

READ_RETRY_STATUSES = frozenset({408, 429, 500, 502, 503, 504})
# The one 409 worth another try: the first request with this key is still running.
IDEMPOTENCY_IN_PROGRESS = "idempotency_in_progress"
# Answers that mean the API refused the write before acting on it.
WRITE_RETRY_STATUSES = frozenset({429, 503})
UNAUTHENTICATED_WRITE_RETRY_STATUSES = frozenset({429})

# Raised before any of the request left: sending it again is always safe.
_NEVER_SENT = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)


def parse_retry_after(
    headers: Mapping[str, str], *, now: Callable[[], float] = time.time
) -> float | None:
    """Seconds to wait from ``Retry-After`` (delta seconds or an HTTP date), or None."""
    raw = headers.get("retry-after")
    if raw is None:
        return None
    raw = raw.strip()
    try:
        seconds = float(raw)
    except ValueError:
        parsed = email.utils.parsedate_tz(raw)
        if parsed is None:
            return None
        seconds = email.utils.mktime_tz(parsed) - now()
    if math.isnan(seconds) or seconds < 0:  # in the past
        return 0.0
    return seconds


def error_code(response: httpx.Response) -> str | None:
    """The API's ``error.code`` in an error response, if it has one."""
    try:
        body = json.loads(response.content)
    except ValueError:
        return None
    if isinstance(body, dict):
        error = body.get("error")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        if isinstance(error, dict):
            code = error.get("code")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
            if isinstance(code, str):
                return code
    return None


def should_retry_exception(exc: httpx.HTTPError, *, kind: RequestKind, replayable: bool) -> bool:
    """Whether a request that failed with ``exc`` (no answer) may be sent again.

    ``replayable``: the request carries an Idempotency-Key and its body is at most 1 MiB,
    so the API answers a repeat from its record instead of acting again.
    """
    if not isinstance(exc, httpx.TransportError):
        return False
    if isinstance(exc, _NEVER_SENT):
        return True
    # A timeout or a dropped connection: the request may have reached the API.
    if kind == "read":
        return True
    return kind == "write" and replayable


def should_retry_response(response: httpx.Response, *, kind: RequestKind) -> bool:
    """Whether an error answer is worth another try (``Retry-After`` is checked apart)."""
    status = response.status_code
    if kind == "read":
        return status in READ_RETRY_STATUSES
    if kind == "unauthenticated_write":
        return status in UNAUTHENTICATED_WRITE_RETRY_STATUSES
    if status == 409:
        # Never idempotency_result_unknown: the first request may have taken effect, and the
        # same key would only get the same answer.
        return error_code(response) == IDEMPOTENCY_IN_PROGRESS
    return status in WRITE_RETRY_STATUSES


def retry_after_too_long(
    headers: Mapping[str, str], *, now: Callable[[], float] = time.time
) -> bool:
    """Whether the API asked for a longer wait than the client sits through."""
    retry_after = parse_retry_after(headers, now=now)
    return retry_after is not None and retry_after > MAX_RETRY_AFTER


def retry_delay(
    retries_done: int,
    headers: Mapping[str, str] | None,
    *,
    random: Callable[[], float],
    now: Callable[[], float] = time.time,
) -> float:
    """Seconds to wait before retry number ``retries_done + 1``.

    The server's ``Retry-After`` wins when it sent one (one longer than
    ``MAX_RETRY_AFTER`` is never waited for: see :func:`retry_after_too_long`).
    Otherwise exponential backoff from ``INITIAL_RETRY_DELAY``, at most ``MAX_RETRY_DELAY``,
    with up to 25% jitter so that many clients do not retry in step.
    """
    if headers is not None:
        retry_after = parse_retry_after(headers, now=now)
        if retry_after is not None:
            return min(retry_after, MAX_RETRY_AFTER)
    backoff = min(INITIAL_RETRY_DELAY * (2**retries_done), MAX_RETRY_DELAY)
    jitter = 1 - 0.25 * random()
    return max(backoff * jitter, 0.0)
