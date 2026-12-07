"""Checking that a webhook delivery came from NexaVoxa.

Every delivery is a POST with ``X-NexaVoxa-Signature: t=<unix seconds>,v1=<hex>``, where
``v1`` is the lowercase hex HMAC-SHA256 of ``"<t>." + <raw body>`` keyed with the endpoint's
signing secret (``whsec_...``). A delivery is genuine when ``v1`` matches (compared in
constant time) and ``t`` is within the tolerance of this machine's clock.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import time
from collections.abc import Mapping
from typing import Any, cast

from pydantic import ValidationError

from ._constants import DEFAULT_WEBHOOK_TOLERANCE, SIGNATURE_HEADER
from .errors import WebhookVerificationError
from .models import WebhookEvent

__all__ = ["compute_signature", "verify_webhook"]

# t: ASCII digits only (str.isdigit() also takes "²"), and few enough to be a real time.
_TIMESTAMP = re.compile(r"[0-9]{1,15}")
# v1: an HMAC-SHA256 in lowercase hex. Anything else is ignored, never compared.
_SIGNATURE = re.compile(r"[0-9a-f]{64}")


def compute_signature(payload: bytes | str, secret: str, timestamp: int) -> str:
    """The ``X-NexaVoxa-Signature`` value the API sends for ``payload`` at ``timestamp``.

    For tests of your own webhook handler: sign a sample body the way the API does.
    """
    body = payload.encode("utf-8") if isinstance(payload, str) else payload
    mac = hmac.new(secret.encode("utf-8"), f"{timestamp}.".encode("ascii") + body, hashlib.sha256)
    return f"t={timestamp},v1={mac.hexdigest()}"


def _header_value(signature_header: str | Mapping[str, str] | None) -> object:
    if signature_header is None:
        msg = f"No {SIGNATURE_HEADER} header: this request was not sent by NexaVoxa."
        raise WebhookVerificationError(msg)
    if isinstance(signature_header, (str, bytes)):
        return signature_header
    # A headers mapping (Flask's request.headers, Django's, httpx's, a plain dict).
    # Typed loosely on purpose: frameworks hand over str or bytes names.
    wanted = SIGNATURE_HEADER.lower()
    for raw_name, value in cast("Mapping[object, object]", signature_header).items():
        name = raw_name.decode("latin-1") if isinstance(raw_name, bytes) else raw_name
        if isinstance(name, str) and name.lower() == wanted:
            return value
    msg = f"No {SIGNATURE_HEADER} header: this request was not sent by NexaVoxa."
    raise WebhookVerificationError(msg)


def _parse(header: object) -> tuple[int, list[bytes]]:
    malformed = f"Malformed {SIGNATURE_HEADER} header: expected t=<unix seconds>,v1=<hex>."
    if isinstance(header, bytes) and header.isascii():
        header = header.decode("ascii")
    if not isinstance(header, str) or not header.isascii():
        raise WebhookVerificationError(malformed)
    timestamp: str | None = None
    signatures: list[bytes] = []
    for part in header.split(","):
        key, sep, value = part.strip().partition("=")
        if not sep:
            continue
        if key == "t":
            timestamp = value
        elif key == "v1" and _SIGNATURE.fullmatch(value):
            signatures.append(value.encode("ascii"))
    if timestamp is None or not _TIMESTAMP.fullmatch(timestamp) or not signatures:
        raise WebhookVerificationError(malformed)
    return int(timestamp), signatures


def _check_tolerance(tolerance: object) -> float:
    """The tolerance in seconds; anything but a finite number, 0 or more, is refused."""
    if (
        isinstance(tolerance, bool)
        or not isinstance(tolerance, (int, float))
        or not math.isfinite(tolerance)
        or tolerance < 0
    ):
        msg = "tolerance must be a finite number of seconds, 0 or more."
        raise WebhookVerificationError(msg)
    return float(tolerance)


def verify_webhook(
    payload: bytes | str,
    signature_header: str | Mapping[str, str] | None,
    secret: str,
    *,
    tolerance: float = DEFAULT_WEBHOOK_TOLERANCE,
) -> WebhookEvent:
    """Check a webhook delivery and return its event.

    Args:
        payload: The request body exactly as it arrived (bytes, or the undecoded text).
            A parsed and re-serialised body never matches.
        signature_header: The ``X-NexaVoxa-Signature`` header's value, or all the request's
            headers (any mapping; the name is matched case-insensitively).
        secret: The endpoint's signing secret, ``whsec_...``.
        tolerance: Refuse a delivery signed more than this many seconds from now, either
            way (default 300). Stops a captured delivery from being replayed later.

    Returns:
        The delivery's body as a :class:`~nexavoxa.models.WebhookEvent`.

    Raises:
        WebhookVerificationError: The header is missing or malformed, the signature does
            not match, the timestamp is outside the tolerance, or the body is not a
            NexaVoxa event in JSON. Also, before anything else, when ``tolerance`` is not
            a finite number of seconds, 0 or more (negative, NaN, infinite or not a number).
    """
    max_skew = _check_tolerance(tolerance)
    if not secret:
        msg = "No webhook secret: pass the endpoint's whsec_... secret."
        raise WebhookVerificationError(msg)
    body = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
    timestamp, signatures = _parse(_header_value(signature_header))

    expected = compute_signature(body, secret, timestamp).split("v1=", 1)[1].encode("ascii")
    if not any(hmac.compare_digest(expected, given) for given in signatures):
        msg = "The signature does not match: wrong secret, or the body was changed."
        raise WebhookVerificationError(msg)
    if abs(time.time() - timestamp) > max_skew:
        msg = (
            f"The delivery was signed {int(abs(time.time() - timestamp))} seconds from now, "
            f"outside the {max_skew:g}-second tolerance: a replay, or this clock is wrong."
        )
        raise WebhookVerificationError(msg)

    try:
        data: Any = json.loads(body)
    except ValueError as e:
        msg = "The delivery body is not JSON."
        raise WebhookVerificationError(msg) from e
    if not isinstance(data, dict):
        msg = "The delivery body is not a JSON object."
        raise WebhookVerificationError(msg)
    try:
        return WebhookEvent.model_validate(data)
    except ValidationError as e:
        msg = "The delivery is signed, but its body is not a NexaVoxa event."
        raise WebhookVerificationError(msg) from e
