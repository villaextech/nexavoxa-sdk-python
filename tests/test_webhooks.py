"""Webhook signature verification against vectors the API's own signing code made.

``fixtures/webhook_vectors.json`` was written by running the API's ``sign`` and
``verify_signature`` functions: each vector records the header the API sends and, for
several clock times, whether the API's own verifier accepts it. The SDK must agree.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import pytest

from nexavoxa import (
    AsyncNexaVoxa,
    NexaVoxa,
    WebhookVerificationError,
    compute_signature,
    verify_webhook,
)
from nexavoxa import _webhook_signature as signature_module
from nexavoxa.models import WebhookEvent

DOC = json.loads(
    (Path(__file__).parent / "fixtures" / "webhook_vectors.json").read_text(encoding="utf-8")
)
VECTORS: list[dict[str, Any]] = DOC["vectors"]


def body_of(vector: dict[str, Any]) -> bytes:
    return base64.b64decode(vector["body_b64"])


@pytest.fixture
def freeze(monkeypatch: pytest.MonkeyPatch):
    def at(timestamp: float) -> None:
        monkeypatch.setattr(signature_module.time, "time", lambda: timestamp)

    return at


@pytest.mark.parametrize("vector", VECTORS, ids=[v["name"] for v in VECTORS])
def test_compute_signature_matches_the_api(vector: dict[str, Any]) -> None:
    assert (
        compute_signature(body_of(vector), vector["secret"], vector["timestamp"])
        == vector["header"]
    )


@pytest.mark.parametrize("vector", VECTORS, ids=[v["name"] for v in VECTORS])
def test_accepts_exactly_what_the_api_accepts(vector: dict[str, Any], freeze: Any) -> None:
    for at, api_accepts in vector["api_accepts_at"].items():
        freeze(int(at))
        if api_accepts:
            event = verify_webhook(body_of(vector), vector["header"], vector["secret"])
            assert isinstance(event, WebhookEvent)
        else:
            with pytest.raises(WebhookVerificationError, match="tolerance"):
                verify_webhook(body_of(vector), vector["header"], vector["secret"])


@pytest.mark.parametrize("vector", VECTORS, ids=[v["name"] for v in VECTORS])
def test_rejects_a_tampered_body(vector: dict[str, Any], freeze: Any) -> None:
    assert vector["api_rejects_tampered_body"]
    freeze(vector["timestamp"])
    with pytest.raises(WebhookVerificationError, match="does not match"):
        verify_webhook(body_of(vector) + b" ", vector["header"], vector["secret"])


@pytest.mark.parametrize("vector", VECTORS, ids=[v["name"] for v in VECTORS])
def test_rejects_the_wrong_secret(vector: dict[str, Any], freeze: Any) -> None:
    assert vector["api_rejects_wrong_secret"]
    freeze(vector["timestamp"])
    with pytest.raises(WebhookVerificationError, match="does not match"):
        verify_webhook(body_of(vector), vector["header"], vector["secret"] + "x")


def test_returns_the_parsed_event(freeze: Any) -> None:
    vector = VECTORS[0]
    freeze(vector["timestamp"])
    event = verify_webhook(body_of(vector), vector["header"], vector["secret"])
    assert event.event == "call.ended"
    assert event.api_version == "2026-09-01"
    assert event.data is not None
    assert event.data["id"].startswith("call_")


def test_accepts_the_body_as_text(freeze: Any) -> None:
    vector = next(v for v in VECTORS if v["name"] == "unicode_raw_utf8")
    freeze(vector["timestamp"])
    text = body_of(vector).decode("utf-8")
    assert verify_webhook(text, vector["header"], vector["secret"]).event == "call.ended"


def test_reserialised_json_does_not_verify(freeze: Any) -> None:
    vector = next(v for v in VECTORS if v["name"] == "unicode_raw_utf8")
    freeze(vector["timestamp"])
    reserialised = json.dumps(json.loads(body_of(vector)))  # spaces, \\u escapes
    with pytest.raises(WebhookVerificationError):
        verify_webhook(reserialised, vector["header"], vector["secret"])


def test_accepts_a_headers_mapping(freeze: Any) -> None:
    vector = VECTORS[0]
    freeze(vector["timestamp"])
    headers = {"Content-Type": "application/json", "x-nexavoxa-signature": vector["header"]}
    assert verify_webhook(body_of(vector), headers, vector["secret"]).event == "call.ended"


@pytest.mark.parametrize(
    "header",
    [
        None,
        "",
        "v1=abc",
        "t=1796346603",
        "t=not-a-number,v1=abc",
        "t=-5,v1=abc",
        "garbage",
    ],
)
def test_rejects_missing_or_malformed_headers(header: str | None, freeze: Any) -> None:
    vector = VECTORS[0]
    freeze(vector["timestamp"])
    with pytest.raises(WebhookVerificationError):
        verify_webhook(body_of(vector), header, vector["secret"])


def test_missing_header_in_a_mapping(freeze: Any) -> None:
    with pytest.raises(WebhookVerificationError, match="No X-NexaVoxa-Signature"):
        verify_webhook(b"{}", {"Content-Type": "application/json"}, "whsec_x")


def test_any_matching_v1_is_accepted(freeze: Any) -> None:
    vector = VECTORS[0]
    freeze(vector["timestamp"])
    t, v1 = vector["header"].split(",")
    header = f"{t},v1={'0' * 64},{v1}"
    assert verify_webhook(body_of(vector), header, vector["secret"]).event == "call.ended"


def test_custom_tolerance(freeze: Any) -> None:
    vector = VECTORS[0]
    freeze(vector["timestamp"] + 100)
    with pytest.raises(WebhookVerificationError, match="tolerance"):
        verify_webhook(body_of(vector), vector["header"], vector["secret"], tolerance=60)
    assert verify_webhook(body_of(vector), vector["header"], vector["secret"], tolerance=120)


def test_signed_non_json_body_is_refused(freeze: Any) -> None:
    freeze(1_800_000_000)
    header = compute_signature(b"not json", "whsec_x", 1_800_000_000)
    with pytest.raises(WebhookVerificationError, match="not JSON"):
        verify_webhook(b"not json", header, "whsec_x")


def test_empty_secret_is_refused() -> None:
    with pytest.raises(WebhookVerificationError, match="secret"):
        verify_webhook(b"{}", "t=1,v1=a", "")


def test_round_trip_with_compute_signature(freeze: Any) -> None:
    freeze(1_800_000_000)
    body = b'{"id":"whd_1","event":"call.started","data":{}}'
    header = compute_signature(body, "whsec_round", 1_800_000_000)
    assert verify_webhook(body, header, "whsec_round").event == "call.started"


async def test_clients_expose_verify(freeze: Any) -> None:
    vector = VECTORS[0]
    freeze(vector["timestamp"])
    sync_client = NexaVoxa(api_key="nxa_test_x", base_url="https://api.test")
    async_client = AsyncNexaVoxa(api_key="nxa_test_x", base_url="https://api.test")
    args = (body_of(vector), vector["header"], vector["secret"])
    assert sync_client.webhooks.verify(*args).event == "call.ended"
    # verify does no I/O, so it is a plain call on the async client too.
    assert async_client.webhooks.verify(*args).event == "call.ended"
    sync_client.close()
    await async_client.close()


# -- hardening: a malformed header is always a WebhookVerificationError ------------

GOOD_TS = 1_800_000_000
GOOD_BODY = b'{"id":"whd_1","event":"call.ended","data":{}}'
GOOD_SECRET = "whsec_hardening"


def good_header() -> str:
    return compute_signature(GOOD_BODY, GOOD_SECRET, GOOD_TS)


@pytest.mark.parametrize(
    "header",
    [
        f"t={GOOD_TS},v1=\u00e9\u00e9",  # non-ASCII signature (hmac.compare_digest would raise)
        "t=\u00b2,v1=" + "a" * 64,  # a superscript two: str.isdigit() says yes, int() says no
        "t=\u0661\u0662,v1=" + "a" * 64,  # Arabic-Indic digits
        "t=" + "9" * 5000 + ",v1=" + "a" * 64,  # longer than int() reads
        f"t={GOOD_TS},v1=" + "A" * 64,  # uppercase hex is not what the API sends
        f"t={GOOD_TS},v1=" + "a" * 63,  # too short
        f"t={GOOD_TS},v1=" + "a" * 65,  # too long
        f"t={GOOD_TS},v1=" + "g" * 64,  # not hex
        f"t={GOOD_TS} ,v1=" + "a" * 64,
        f"t=+{GOOD_TS},v1=" + "a" * 64,
        f"t={GOOD_TS}.5,v1=" + "a" * 64,
        "t=1800000000,v1=" + "a" * 64 + "\u200b",  # a zero-width space
    ],
)
def test_malformed_headers_raise_the_verification_error(header: str, freeze: Any) -> None:
    freeze(GOOD_TS)
    with pytest.raises(WebhookVerificationError):
        verify_webhook(GOOD_BODY, header, GOOD_SECRET)


def test_non_ascii_anywhere_in_the_header_is_refused(freeze: Any) -> None:
    freeze(GOOD_TS)
    header = good_header() + ",note=caf\u00e9"
    with pytest.raises(WebhookVerificationError, match="Malformed"):
        verify_webhook(GOOD_BODY, header, GOOD_SECRET)


def test_a_bad_v1_next_to_a_good_one_is_ignored(freeze: Any) -> None:
    freeze(GOOD_TS)
    t, v1 = good_header().split(",")
    header = f"{t},v1=\u00e9\u00e9,v1=XYZ,{v1}"
    with pytest.raises(WebhookVerificationError, match="Malformed"):
        # Non-ASCII anywhere still refuses the whole header.
        verify_webhook(GOOD_BODY, header, GOOD_SECRET)
    header = f"{t},v1=XYZ,v1={'A' * 64},{v1}"
    assert verify_webhook(GOOD_BODY, header, GOOD_SECRET).event == "call.ended"


BAD_TOLERANCE = r"^tolerance must be a finite number of seconds, 0 or more\.$"


@pytest.mark.parametrize(
    "tolerance", [float("nan"), float("inf"), float("-inf"), -1, -0.5, "300", None, True]
)
def test_a_bad_tolerance_raises_the_verification_error(tolerance: Any, freeze: Any) -> None:
    freeze(GOOD_TS)  # the delivery itself is good: only the tolerance is wrong
    with pytest.raises(WebhookVerificationError, match=BAD_TOLERANCE):
        verify_webhook(GOOD_BODY, good_header(), GOOD_SECRET, tolerance=tolerance)


def test_a_bad_tolerance_is_checked_before_the_header(freeze: Any) -> None:
    freeze(GOOD_TS)
    with pytest.raises(WebhookVerificationError, match=BAD_TOLERANCE):
        verify_webhook(GOOD_BODY, None, GOOD_SECRET, tolerance=float("nan"))


def test_the_client_method_refuses_a_bad_tolerance_too(freeze: Any) -> None:
    freeze(GOOD_TS)
    client = NexaVoxa(api_key="nxa_test_x")
    with pytest.raises(WebhookVerificationError, match=BAD_TOLERANCE):
        client.webhooks.verify(GOOD_BODY, good_header(), GOOD_SECRET, tolerance=float("nan"))


def test_zero_tolerance_accepts_only_the_same_second(freeze: Any) -> None:
    freeze(GOOD_TS)
    assert verify_webhook(GOOD_BODY, good_header(), GOOD_SECRET, tolerance=0)
    freeze(GOOD_TS + 1)
    with pytest.raises(WebhookVerificationError, match="tolerance"):
        verify_webhook(GOOD_BODY, good_header(), GOOD_SECRET, tolerance=0)


def test_a_bytes_header_and_bytes_names_are_read(freeze: Any) -> None:
    freeze(GOOD_TS)
    raw = good_header().encode("ascii")
    assert verify_webhook(GOOD_BODY, raw, GOOD_SECRET)  # type: ignore[arg-type]
    headers = {b"x-nexavoxa-signature": raw, 1: "ignored"}
    assert verify_webhook(GOOD_BODY, headers, GOOD_SECRET)  # type: ignore[arg-type]


def test_a_non_ascii_bytes_header_is_refused(freeze: Any) -> None:
    freeze(GOOD_TS)
    with pytest.raises(WebhookVerificationError, match="Malformed"):
        verify_webhook(GOOD_BODY, "t=1,v1=\u00e9".encode(), GOOD_SECRET)  # type: ignore[arg-type]


def test_a_signed_body_that_is_not_an_event_is_refused(freeze: Any) -> None:
    freeze(GOOD_TS)
    body = b'{"id": 123, "event": ["not", "a", "string"]}'
    header = compute_signature(body, GOOD_SECRET, GOOD_TS)
    with pytest.raises(WebhookVerificationError, match="not a NexaVoxa event"):
        verify_webhook(body, header, GOOD_SECRET)
