"""Every SDK method, against a mocked API: the request it sends and what it returns.

The expected method and path here are written out by hand, independently of the
library's registry, so a wrong registry entry fails this test too.
"""

from __future__ import annotations

import inspect
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import parse_qsl

import httpx
import pytest
import respx

from nexavoxa import AsyncNexaVoxa, AsyncPage, NexaVoxa, SyncPage
from nexavoxa import models as m
from nexavoxa._registry import OPERATIONS

from .conftest import API_KEY

AGENT = {"id": 42, "object": "agent", "name": "Front desk", "llm": {"provider": "openai"}}
TEMPLATE = {"id": 3, "object": "agent_template", "name": "Dental front desk"}
WEB_KEY = {"id": 17, "object": "web_call_key", "agent_id": 42, "public_key": "pk_x"}
CALL = {"id": "call_1", "object": "call", "status": "queued", "agent_id": 42}
WEB_CALL = {"id": "call_2", "object": "call", "direction": "web", "token": "t", "url": "wss://x"}
CAMPAIGN = {"id": 7, "object": "campaign", "status": "draft", "progress": {"total": 1}}
RESULT_ROW = {"to": "+14155550100", "name": "Maria", "status": "pending", "attempts": 0}
NUMBER = {"id": "ST_1", "object": "phone_number", "numbers": ["+14155550100"], "agent_id": 42}
KB = {"id": "4821_clinic_faq", "object": "knowledge_base", "name": "Clinic FAQ"}
DOC = {"id": "cleaning_prices", "object": "kb_document", "status": "ready"}
ENDPOINT = {"id": "whep_1", "object": "webhook_endpoint", "url": "https://example.com/hook"}
DELIVERY = {"id": "whd_1", "object": "webhook_delivery", "status": "pending"}


def listed(*items: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"object": "list", "data": list(items), **extra}


def paged(*items: dict[str, Any]) -> dict[str, Any]:
    return {"object": "list", "data": list(items), "has_more": False}


@dataclass
class Case:
    op: str
    call: Callable[[Any], Any]
    method: str
    path: str
    query: dict[str, str] = field(default_factory=lambda: {})
    body: Any = None
    status: int = 200
    response: Any = None
    returns: type | None = None
    multipart: bool = False
    paged: bool = False


CASES: list[Case] = [
    # -- Agents
    Case(
        "agents.create",
        lambda c: c.agents.create(
            template_id=2,
            name="Front desk",
            welcome_message=None,
            greeting={"mode": "enabled", "interruptible": True},
            tools=[{"type": "end_call"}],
            capture_fields=[{"key": "email", "label": "Email", "type": "email"}],
        ),
        "POST",
        "/v1/agents",
        body={
            "template_id": 2,
            "name": "Front desk",
            "welcome_message": None,
            "greeting": {"mode": "enabled", "interruptible": True},
            "tools": [{"type": "end_call"}],
            "capture_fields": [{"key": "email", "label": "Email", "type": "email"}],
        },
        status=201,
        response=AGENT,
        returns=m.Agent,
    ),
    Case(
        "agents.list",
        lambda c: c.agents.list(limit=5),
        "GET",
        "/v1/agents",
        query={"limit": "5"},
        response=paged(AGENT),
        returns=m.Agent,
        paged=True,
    ),
    Case(
        "agents.templates",
        lambda c: c.agents.templates(),
        "GET",
        "/v1/agents/templates",
        response=listed(TEMPLATE),
        returns=m.AgentTemplateList,
    ),
    Case(
        "agents.options",
        lambda c: c.agents.options(),
        "GET",
        "/v1/agents/options",
        response={"object": "agent_options", "greeting_modes": ["enabled"]},
        returns=m.AgentOptions,
    ),
    Case(
        "agents.get",
        lambda c: c.agents.get(42),
        "GET",
        "/v1/agents/42",
        response=AGENT,
        returns=m.Agent,
    ),
    Case(
        "agents.update",
        lambda c: c.agents.update(42, welcome_message=None, llm={"temperature": 0.2}),
        "PATCH",
        "/v1/agents/42",
        body={"welcome_message": None, "llm": {"temperature": 0.2}},
        response=AGENT,
        returns=m.Agent,
    ),
    Case(
        "agents.delete",
        lambda c: c.agents.delete(42),
        "DELETE",
        "/v1/agents/42",
        status=204,
    ),
    Case(
        "agents.web_keys.create",
        lambda c: c.agents.web_keys.create(
            42, allowed_origins=("https://www.example.com",), daily_call_limit=50
        ),
        "POST",
        "/v1/agents/42/web-keys",
        body={"allowed_origins": ["https://www.example.com"], "daily_call_limit": 50},
        status=201,
        response=WEB_KEY,
        returns=m.WebCallKey,
    ),
    Case(
        "agents.web_keys.list",
        lambda c: c.agents.web_keys.list(42),
        "GET",
        "/v1/agents/42/web-keys",
        response=listed(WEB_KEY),
        returns=m.WebCallKeyList,
    ),
    Case(
        "agents.web_keys.update",
        lambda c: c.agents.web_keys.update(42, 17, enabled=False, turnstile_secret=None),
        "PATCH",
        "/v1/agents/42/web-keys/17",
        body={"enabled": False, "turnstile_secret": None},
        response=WEB_KEY,
        returns=m.WebCallKey,
    ),
    Case(
        "agents.web_keys.delete",
        lambda c: c.agents.web_keys.delete(42, 17),
        "DELETE",
        "/v1/agents/42/web-keys/17",
        status=204,
    ),
    # -- Calls
    Case(
        "calls.create",
        lambda c: c.calls.create(
            agent_id=42,
            to="+14155550100",
            variables={"first_name": "Maria"},
            overrides={"max_duration_secs": 300},
            metadata={"crm_id": "lead_1"},
        ),
        "POST",
        "/v1/calls",
        body={
            "agent_id": 42,
            "to": "+14155550100",
            "variables": {"first_name": "Maria"},
            "overrides": {"max_duration_secs": 300},
            "metadata": {"crm_id": "lead_1"},
        },
        status=202,
        response=CALL,
        returns=m.Call,
    ),
    Case(
        "calls.list",
        lambda c: c.calls.list(
            status="completed",
            to="+14155550100",
            created_after=datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc),
            agent_id=42,
            limit=10,
        ),
        "GET",
        "/v1/calls",
        query={
            "status": "completed",
            "to": "+14155550100",
            "created_after": "2026-12-01T09:00:00+00:00",
            "agent_id": "42",
            "limit": "10",
        },
        response=paged(CALL),
        returns=m.Call,
        paged=True,
    ),
    Case(
        "calls.get",
        lambda c: c.calls.get("call_1"),
        "GET",
        "/v1/calls/call_1",
        response=CALL,
        returns=m.Call,
    ),
    Case(
        "calls.erase",
        lambda c: c.calls.erase("call_1"),
        "DELETE",
        "/v1/calls/call_1",
        response={"id": "call_1", "object": "call", "erased": True, "recordings": 1},
        returns=m.CallErasure,
    ),
    Case(
        "calls.recording",
        lambda c: c.calls.recording("call_1"),
        "GET",
        "/v1/calls/call_1/recording",
        response={"object": "recording", "call_id": "call_1", "url": "https://r.example/x"},
        returns=m.CallRecording,
    ),
    Case(
        "calls.set_outcome",
        lambda c: c.calls.set_outcome("call_1", outcome="booked", detail="Tuesday 3pm"),
        "PATCH",
        "/v1/calls/call_1/outcome",
        body={"outcome": "booked", "detail": "Tuesday 3pm"},
        response=CALL,
        returns=m.Call,
    ),
    Case(
        "calls.create_web",
        lambda c: c.calls.create_web(agent_id=42, contact_name="Maria"),
        "POST",
        "/v1/calls/web",
        body={"agent_id": 42, "contact_name": "Maria"},
        status=201,
        response=WEB_CALL,
        returns=m.WebCall,
    ),
    Case(
        "calls.create_browser",
        lambda c: c.calls.create_browser(
            public_key="pk_test_0000",
            metadata={"page": "/pricing"},
            origin="https://www.example.com",
        ),
        "POST",
        "/v1/calls/web/browser",
        body={"public_key": "pk_test_0000", "metadata": {"page": "/pricing"}},
        status=201,
        response=WEB_CALL,
        returns=m.WebCall,
    ),
    # -- Campaigns
    Case(
        "campaigns.create",
        lambda c: c.campaigns.create(
            name="Reminders",
            agent_id=42,
            contacts=[{"to": "+14155550100", "name": "Maria", "variables": {"day": "Tue"}}],
            max_concurrent_calls=2,
        ),
        "POST",
        "/v1/campaigns",
        body={
            "name": "Reminders",
            "agent_id": 42,
            "contacts": [{"to": "+14155550100", "name": "Maria", "variables": {"day": "Tue"}}],
            "max_concurrent_calls": 2,
        },
        status=201,
        response=CAMPAIGN,
        returns=m.Campaign,
    ),
    Case(
        "campaigns.list",
        lambda c: c.campaigns.list(),
        "GET",
        "/v1/campaigns",
        response=paged(CAMPAIGN),
        returns=m.Campaign,
        paged=True,
    ),
    Case(
        "campaigns.get",
        lambda c: c.campaigns.get(7),
        "GET",
        "/v1/campaigns/7",
        response=CAMPAIGN,
        returns=m.Campaign,
    ),
    Case(
        "campaigns.delete", lambda c: c.campaigns.delete(7), "DELETE", "/v1/campaigns/7", status=204
    ),
    Case(
        "campaigns.start",
        lambda c: c.campaigns.start(7),
        "POST",
        "/v1/campaigns/7/start",
        response=CAMPAIGN,
        returns=m.Campaign,
    ),
    Case(
        "campaigns.pause",
        lambda c: c.campaigns.pause(7),
        "POST",
        "/v1/campaigns/7/pause",
        response=CAMPAIGN,
        returns=m.Campaign,
    ),
    Case(
        "campaigns.resume",
        lambda c: c.campaigns.resume(7),
        "POST",
        "/v1/campaigns/7/resume",
        response=CAMPAIGN,
        returns=m.Campaign,
    ),
    Case(
        "campaigns.cancel",
        lambda c: c.campaigns.cancel(7),
        "POST",
        "/v1/campaigns/7/cancel",
        response=CAMPAIGN,
        returns=m.Campaign,
    ),
    Case(
        "campaigns.results",
        lambda c: c.campaigns.results(7, limit=2),
        "GET",
        "/v1/campaigns/7/results",
        query={"limit": "2"},
        response=paged(RESULT_ROW),
        returns=m.CampaignResult,
        paged=True,
    ),
    # -- Phone numbers
    Case(
        "phone_numbers.list",
        lambda c: c.phone_numbers.list(),
        "GET",
        "/v1/phone-numbers",
        response=listed(NUMBER),
        returns=m.PhoneNumberList,
    ),
    Case(
        "phone_numbers.register",
        lambda c: c.phone_numbers.register(phone_number="+14155550100", agent_id=42, name="Main"),
        "POST",
        "/v1/phone-numbers",
        body={"phone_number": "+14155550100", "agent_id": 42, "name": "Main"},
        status=201,
        response=NUMBER,
        returns=m.PhoneNumber,
    ),
    Case(
        "phone_numbers.search_available",
        lambda c: c.phone_numbers.search_available(country="US", area_code="415", limit=3),
        "GET",
        "/v1/phone-numbers/available",
        query={"country": "US", "area_code": "415", "limit": "3"},
        response=listed({"phone_number": "+14155550100", "capabilities": {"voice": True}}),
        returns=m.AvailablePhoneNumberList,
    ),
    Case(
        "phone_numbers.purchase",
        lambda c: c.phone_numbers.purchase(phone_number="+14155550100", label="Main"),
        "POST",
        "/v1/phone-numbers/purchase",
        body={"phone_number": "+14155550100", "label": "Main"},
        status=201,
        response={"phone_number": "+14155550100", "wired": True, "sip_trunk_id": "ST_1"},
        returns=m.PurchasedPhoneNumber,
    ),
    Case(
        "phone_numbers.assign",
        lambda c: c.phone_numbers.assign("+14155550100", agent_id=42),
        "POST",
        "/v1/phone-numbers/%2B14155550100/assign",
        body={"agent_id": 42},
        response=NUMBER,
        returns=m.PhoneNumber,
    ),
    Case(
        "phone_numbers.reply_status",
        lambda c: c.phone_numbers.reply_status(["+14155550100", "+14155550101"]),
        "GET",
        "/v1/phone-numbers/replies",
        query={"numbers": "+14155550100,+14155550101"},
        response={
            "twilioConnected": True,
            "items": [{"number": "+14155550100", "repliesOn": False}],
        },
        returns=m.ReplyStatus,
    ),
    Case(
        "phone_numbers.enable_replies",
        lambda c: c.phone_numbers.enable_replies("ST_1"),
        "POST",
        "/v1/phone-numbers/ST_1/enable-replies",
        response={"number": "+14155550100", "repliesOn": True, "changed": True},
        returns=m.EnableRepliesResult,
    ),
    # -- Knowledge bases
    Case(
        "knowledge_bases.create",
        lambda c: c.knowledge_bases.create(name="Clinic FAQ", text="Open 9 to 5."),
        "POST",
        "/v1/knowledge-bases",
        body={"name": "Clinic FAQ", "text": "Open 9 to 5."},
        status=201,
        response=KB,
        returns=m.KnowledgeBase,
    ),
    Case(
        "knowledge_bases.list",
        lambda c: c.knowledge_bases.list(),
        "GET",
        "/v1/knowledge-bases",
        response=paged(KB),
        returns=m.KnowledgeBase,
        paged=True,
    ),
    Case(
        "knowledge_bases.get",
        lambda c: c.knowledge_bases.get("4821_clinic_faq"),
        "GET",
        "/v1/knowledge-bases/4821_clinic_faq",
        response=KB,
        returns=m.KnowledgeBase,
    ),
    Case(
        "knowledge_bases.delete",
        lambda c: c.knowledge_bases.delete("4821_clinic_faq"),
        "DELETE",
        "/v1/knowledge-bases/4821_clinic_faq",
        status=204,
    ),
    Case(
        "knowledge_bases.documents.list",
        lambda c: c.knowledge_bases.documents.list("kb_1", limit=50),
        "GET",
        "/v1/knowledge-bases/kb_1/documents",
        query={"limit": "50"},
        response=paged(DOC),
        returns=m.KnowledgeBaseDocument,
        paged=True,
    ),
    Case(
        "knowledge_bases.documents.add",
        lambda c: c.knowledge_bases.documents.add("kb_1", url="https://www.example.com/faq"),
        "POST",
        "/v1/knowledge-bases/kb_1/documents",
        body={"url": "https://www.example.com/faq"},
        status=202,
        response=DOC,
        returns=m.KnowledgeBaseDocument,
    ),
    Case(
        "knowledge_bases.documents.upload",
        lambda c: c.knowledge_bases.documents.upload(
            "kb_1", b"Opening hours: 9 to 5.", filename="hours.txt", title="Hours"
        ),
        "POST",
        "/v1/knowledge-bases/kb_1/documents/upload",
        status=202,
        response=DOC,
        returns=m.KnowledgeBaseDocument,
        multipart=True,
    ),
    Case(
        "knowledge_bases.documents.get",
        lambda c: c.knowledge_bases.documents.get("kb_1", "https://www.example.com/faq?x=1"),
        "GET",
        "/v1/knowledge-bases/kb_1/documents/https%3A%2F%2Fwww.example.com%2Ffaq%3Fx%3D1",
        response=DOC,
        returns=m.KnowledgeBaseDocument,
    ),
    Case(
        "knowledge_bases.documents.delete",
        lambda c: c.knowledge_bases.documents.delete("kb_1", "cleaning_prices"),
        "DELETE",
        "/v1/knowledge-bases/kb_1/documents/cleaning_prices",
        status=204,
    ),
    # -- Webhooks
    Case(
        "webhooks.create",
        lambda c: c.webhooks.create(url="https://example.com/hook", events=["call.ended"]),
        "POST",
        "/v1/webhook-endpoints",
        body={"url": "https://example.com/hook", "events": ["call.ended"]},
        status=201,
        response={**ENDPOINT, "secret": "whsec_x"},
        returns=m.WebhookEndpoint,
    ),
    Case(
        "webhooks.list",
        lambda c: c.webhooks.list(),
        "GET",
        "/v1/webhook-endpoints",
        response=listed(ENDPOINT, events=["call.ended"]),
        returns=m.WebhookEndpointList,
    ),
    Case(
        "webhooks.list_event_types",
        lambda c: c.webhooks.list_event_types(),
        "GET",
        "/v1/webhook-endpoints/events",
        response=listed({"event": "call.ended", "description": "A call finished."}, wildcard="*"),
        returns=m.WebhookEventTypeList,
    ),
    Case(
        "webhooks.update",
        lambda c: c.webhooks.update("whep_1", enabled=False, description=None),
        "PATCH",
        "/v1/webhook-endpoints/whep_1",
        body={"enabled": False, "description": None},
        response=ENDPOINT,
        returns=m.WebhookEndpoint,
    ),
    Case(
        "webhooks.delete",
        lambda c: c.webhooks.delete("whep_1"),
        "DELETE",
        "/v1/webhook-endpoints/whep_1",
        status=204,
    ),
    Case(
        "webhooks.list_deliveries",
        lambda c: c.webhooks.list_deliveries("whep_1", status="failed"),
        "GET",
        "/v1/webhook-endpoints/whep_1/deliveries",
        query={"status": "failed"},
        response=paged(DELIVERY),
        returns=m.WebhookDelivery,
        paged=True,
    ),
    Case(
        "webhooks.retry_delivery",
        lambda c: c.webhooks.retry_delivery("whep_1", "whd_1"),
        "POST",
        "/v1/webhook-endpoints/whep_1/deliveries/whd_1/retry",
        status=202,
        response=DELIVERY,
        returns=m.WebhookDelivery,
    ),
    Case(
        "webhooks.rotate_secret",
        lambda c: c.webhooks.rotate_secret("whep_1"),
        "POST",
        "/v1/webhook-endpoints/whep_1/rotate-secret",
        response={**ENDPOINT, "secret": "whsec_y"},
        returns=m.WebhookEndpoint,
    ),
    Case(
        "webhooks.test",
        lambda c: c.webhooks.test("whep_1", event="call.started"),
        "POST",
        "/v1/webhook-endpoints/whep_1/test",
        query={"event": "call.started"},
        status=202,
        response={"delivery_id": "whd_2", "status": "pending", "event": "call.started"},
        returns=m.WebhookTestResult,
    ),
    # -- Billing
    Case(
        "billing.balance",
        lambda c: c.billing.balance(),
        "GET",
        "/v1/billing/balance",
        response={"object": "balance", "balance_cents": 2500, "currency": "USD"},
        returns=m.Balance,
    ),
    Case(
        "billing.usage",
        lambda c: c.billing.usage(from_=date(2026, 11, 1), to="2026-11-30", group_by="agent"),
        "GET",
        "/v1/billing/usage",
        query={"from": "2026-11-01", "to": "2026-11-30", "group_by": "agent"},
        response={"object": "usage", "from": "2026-11-01", "to": "2026-11-30", "items": []},
        returns=m.Usage,
    ),
    Case(
        "billing.create_top_up_link",
        lambda c: c.billing.create_top_up_link(amount_cents=5000),
        "POST",
        "/v1/billing/top-up-links",
        body={"amount_cents": 5000},
        status=201,
        response={"object": "top_up_link", "url": "https://pay.example/x", "amount_cents": 5000},
        returns=m.TopUpLink,
    ),
]


def test_every_operation_has_a_case() -> None:
    names = [case.op for case in CASES]
    assert len(names) == len(set(names)), "an operation is tested twice"
    assert set(names) == set(OPERATIONS), set(OPERATIONS) ^ set(names)


def _mock(router: respx.MockRouter, case: Case) -> respx.Route:
    if case.status == 204:
        response = httpx.Response(204, headers={"X-Request-Id": "req_test"})
    else:
        response = httpx.Response(
            case.status, json=case.response, headers={"X-Request-Id": "req_test"}
        )
    return router.route().mock(return_value=response)


def _check_request(request: httpx.Request, case: Case) -> None:
    op = OPERATIONS[case.op]
    assert request.method == case.method
    raw_path, _, raw_query = request.url.raw_path.decode("ascii").partition("?")
    assert raw_path == case.path
    assert dict(parse_qsl(raw_query, keep_blank_values=True)) == case.query
    # Every reserved character in the query is percent-encoded (an E.164 "+" as %2B).
    assert "+" not in raw_query

    headers = request.headers
    assert headers["user-agent"].startswith("nexavoxa-python/")
    if op.auth:
        assert headers["authorization"] == f"Bearer {API_KEY}"
    else:
        assert "authorization" not in headers
    if op.idempotent:
        key = headers["idempotency-key"]
        assert uuid.UUID(key).version == 4
    else:
        assert "idempotency-key" not in headers

    if case.multipart:
        assert headers["content-type"].startswith("multipart/form-data; boundary=")
        assert int(headers["content-length"]) == len(request.content)
        assert b'filename="hours.txt"' in request.content
        assert b"Opening hours: 9 to 5." in request.content
    elif case.body is None:
        assert request.content == b""
    else:
        assert headers["content-type"] == "application/json"
        assert json.loads(request.content) == case.body


def _check_result(result: Any, case: Case, *, is_async: bool) -> None:
    if case.status == 204:
        assert result is None
        return
    assert case.returns is not None
    if case.paged:
        assert isinstance(result, AsyncPage if is_async else SyncPage)
        assert result.has_more is False
        assert all(isinstance(item, case.returns) for item in result.data)
        assert len(result.data) == len(case.response["data"])
        assert result.request_id == "req_test"
        return
    assert isinstance(result, case.returns)
    assert result.request_id == "req_test"
    # Forward compatible: every field the API sent is kept, under its own name.
    assert result.to_dict() == case.response


@pytest.mark.parametrize("case", CASES, ids=[c.op for c in CASES])
def test_sync_method(case: Case, client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = _mock(mock_api, case)
    result = case.call(client)
    assert route.call_count == 1
    _check_request(route.calls.last.request, case)
    _check_result(result, case, is_async=False)


@pytest.mark.parametrize("case", CASES, ids=[c.op for c in CASES])
async def test_async_method(
    case: Case, async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = _mock(mock_api, case)
    result = case.call(async_client)
    assert inspect.isawaitable(result)
    result = await result
    assert route.call_count == 1
    _check_request(route.calls.last.request, case)
    _check_result(result, case, is_async=True)


def test_browser_call_sends_origin_and_no_api_key(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.post("/v1/calls/web/browser").mock(
        return_value=httpx.Response(201, json=WEB_CALL)
    )
    client.calls.create_browser(public_key="pk_x", origin="http://localhost:3000")
    request = route.calls.last.request
    assert request.headers["origin"] == "http://localhost:3000"
    assert "authorization" not in request.headers


def test_unknown_fields_are_kept(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/calls/call_1").mock(
        return_value=httpx.Response(
            200,
            json={
                **CALL,
                "brand_new_field": {"nested": [1, 2]},
                "outcome": {"value": "booked", "confidence": 0.9},
            },
        )
    )
    call = client.calls.get("call_1")
    assert call.brand_new_field == {"nested": [1, 2]}  # type: ignore[attr-defined]
    assert call.outcome is not None
    assert call.outcome.value == "booked"
    assert call.outcome.confidence == 0.9  # type: ignore[attr-defined]
    assert call.to_dict()["brand_new_field"] == {"nested": [1, 2]}


def test_usage_from_field_uses_the_api_name(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/billing/usage").mock(
        return_value=httpx.Response(200, json={"object": "usage", "from": "2026-11-01"})
    )
    usage = client.billing.usage()
    assert usage.from_ == "2026-11-01"
    assert usage.to_dict()["from"] == "2026-11-01"


def test_list_objects_iterate_their_items(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/webhook-endpoints").mock(
        return_value=httpx.Response(
            200, json=listed(ENDPOINT, {**ENDPOINT, "id": "whep_2"}, events=["call.ended"])
        )
    )
    endpoints = client.webhooks.list()
    assert [e.id for e in endpoints] == ["whep_1", "whep_2"]
    assert len(endpoints) == 2
    assert endpoints[1].id == "whep_2"
    assert endpoints.events == ["call.ended"]


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.calls.get(""),
        lambda c: c.calls.erase("   "),
        lambda c: c.agents.web_keys.delete(42, ""),
        lambda c: c.knowledge_bases.documents.list(""),
        # Dot segments: the URL resolves them, encoded or not. DELETE .../documents/..
        # would be DELETE on the knowledge base itself.
        lambda c: c.knowledge_bases.documents.delete("kb_1", ".."),
        lambda c: c.knowledge_bases.documents.delete("kb_1", "."),
        lambda c: c.knowledge_bases.documents.get("..", "doc"),
        lambda c: c.agents.web_keys.delete(42, ".."),  # type: ignore[arg-type]
        lambda c: c.agents.get(".."),  # type: ignore[arg-type]
        lambda c: c.webhooks.retry_delivery("whep_1", "."),
        lambda c: c.phone_numbers.assign("..", agent_id=1),
    ],
)
def test_empty_and_dot_ids_are_refused_before_any_request(
    call: Callable[[NexaVoxa], Any], client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.route().mock(return_value=httpx.Response(200, json={}))
    with pytest.raises(ValueError, match=r"must not be empty, '\.' or '\.\.'"):
        call(client)
    assert route.call_count == 0


@pytest.mark.parametrize("doc_id", ["...", "a..b", "..x", "./x", "../x", "%2e%2e"])
def test_ids_with_dots_inside_are_sent_encoded(
    doc_id: str, client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.route().mock(return_value=httpx.Response(204))
    client.knowledge_bases.documents.delete("kb_1", doc_id)
    raw_path = route.calls.last.request.url.raw_path.decode()
    assert raw_path.startswith("/v1/knowledge-bases/kb_1/documents/")
    assert raw_path.count("/") == 5  # one segment, never resolved


async def test_async_dot_ids_are_refused(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.route().mock(return_value=httpx.Response(204))
    with pytest.raises(ValueError, match="must not be empty"):
        await async_client.knowledge_bases.documents.delete("kb_1", "..")
    with pytest.raises(ValueError, match="must not be empty"):
        async_client.knowledge_bases.documents.list("..")
    assert route.call_count == 0


@pytest.mark.parametrize(
    ("given", "sent"),
    [
        (datetime(2026, 11, 1, 23, 30, tzinfo=timezone.utc), "2026-11-01"),
        (datetime(2026, 11, 30, 0, 0), "2026-11-30"),
        (date(2026, 11, 2), "2026-11-02"),
        ("2026-11-03", "2026-11-03"),
    ],
)
def test_usage_sends_days_for_its_date_parameters(
    given: Any, sent: str, client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/billing/usage").mock(
        return_value=httpx.Response(200, json={"object": "usage"})
    )
    client.billing.usage(from_=given, to=given)
    params = dict(parse_qsl(route.calls.last.request.url.query.decode()))
    assert params == {"from": sent, "to": sent}


async def test_async_usage_sends_days(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/billing/usage").mock(
        return_value=httpx.Response(200, json={"object": "usage"})
    )
    await async_client.billing.usage(from_=datetime(2026, 11, 1, 12, 0))
    assert route.calls.last.request.url.params["from"] == "2026-11-01"


def test_own_idempotency_key_is_sent(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=httpx.Response(202, json=CALL))
    client.calls.create(agent_id=42, to="+14155550100", idempotency_key="order-1234-call")
    assert route.calls.last.request.headers["idempotency-key"] == "order-1234-call"


def test_each_call_gets_a_new_idempotency_key(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.post("/v1/calls").mock(return_value=httpx.Response(202, json=CALL))
    client.calls.create(agent_id=42, to="+14155550100")
    client.calls.create(agent_id=42, to="+14155550100")
    first, second = (c.request.headers["idempotency-key"] for c in route.calls)
    assert first != second
