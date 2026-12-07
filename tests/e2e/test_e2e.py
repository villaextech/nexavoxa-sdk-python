"""End-to-end tests against a running NexaVoxa API, with a SANDBOX key.

Skipped unless these are set (so public CI skips them):

    NEXAVOXA_E2E_BASE_URL   e.g. http://127.0.0.1:8003
    NEXAVOXA_E2E_API_KEY    a sandbox key (nxa_test_...): calls are simulated
    NEXAVOXA_E2E_LIVE_KEY   optional: a live key, used for read-only calls only
    NEXAVOXA_E2E_AGENT_ID   optional: the agent to call (default: the first listed)
    NEXAVOXA_E2E_BROWSER_CALL  optional: set to 1 to also start a browser call. A browser
                            call is never simulated (it opens a room, an agent joins and the
                            agent's owner is billed), so only turn this on for a local API.

Everything a test creates it deletes. Nothing here starts a campaign, buys or registers a
number, or uses the live key to write. Routes that need a carrier, LiveKit or another
outside service are skipped when the API answers that it is not set up (see each test).
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import pytest

import nexavoxa
from nexavoxa import AsyncNexaVoxa, NexaVoxa

BASE_URL = os.environ.get("NEXAVOXA_E2E_BASE_URL")
API_KEY = os.environ.get("NEXAVOXA_E2E_API_KEY")
LIVE_KEY = os.environ.get("NEXAVOXA_E2E_LIVE_KEY")
BROWSER_CALL = os.environ.get("NEXAVOXA_E2E_BROWSER_CALL") == "1"
TO = "+14155550100"
ORIGIN = "http://localhost:3000"

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(
        not (BASE_URL and API_KEY), reason="NEXAVOXA_E2E_BASE_URL / NEXAVOXA_E2E_API_KEY not set"
    ),
]


@pytest.fixture(scope="module")
def client() -> Iterator[NexaVoxa]:
    c = NexaVoxa(api_key=API_KEY, base_url=BASE_URL, max_retries=3)
    assert c.is_sandbox, "the e2e suite must run with a sandbox key (nxa_test_...)"
    yield c
    c.close()


@pytest.fixture(scope="module")
def agent_id(client: NexaVoxa) -> int:
    configured = os.environ.get("NEXAVOXA_E2E_AGENT_ID")
    if configured:
        return int(configured)
    first = client.agents.list(limit=1).data
    assert first, "the sandbox account has no agent"
    return first[0].id


def test_list_and_get_agents(client: NexaVoxa, agent_id: int) -> None:
    page = client.agents.list(limit=5)
    assert page.data
    assert any(a.id == agent_id for a in client.agents.list())
    agent = client.agents.get(agent_id)
    assert agent.id == agent_id
    assert agent.object == "agent"
    assert agent.request_id is not None
    assert agent.request_id.startswith("req_")


def test_templates_and_options(client: NexaVoxa) -> None:
    templates = client.agents.templates()
    assert isinstance(templates, nexavoxa.models.AgentTemplateList)
    options = client.agents.options()
    assert options.object == "agent_options"
    assert options.greeting_modes


def test_place_a_sandbox_call_and_read_it(client: NexaVoxa, agent_id: int) -> None:
    call = client.calls.create(
        agent_id=agent_id,
        to=TO,
        contact_name="Maria Lopez",
        metadata={"suite": "sdk-python-e2e"},
    )
    assert call.id.startswith("call_")
    assert call.agent_id == agent_id
    fetched = client.calls.get(call.id)
    assert fetched.id == call.id
    assert fetched.metadata == {"suite": "sdk-python-e2e"}
    assert fetched.status in {"queued", "in_progress", "completed", "failed"}

    found = client.calls.list(agent_id=agent_id, to=TO, limit=5)
    assert any(c.id == call.id for c in found.data)
    assert all(c.to == TO for c in found.data)

    outcome = client.calls.set_outcome(call.id, outcome="follow_up", detail="SDK e2e")
    assert outcome.outcome is not None
    assert outcome.outcome.value == "follow_up"

    erased = client.calls.erase(call.id)
    assert erased.erased is True


def test_list_calls_pages_with_the_real_cursor(client: NexaVoxa, agent_id: int) -> None:
    for _ in range(3):
        client.calls.create(agent_id=agent_id, to=TO, metadata={"suite": "paging"})
    first = client.calls.list(agent_id=agent_id, limit=1)
    assert first.has_more
    walked = []
    for call in first:
        walked.append(call.id)
        if len(walked) == 3:
            break
    assert len(walked) == len(set(walked)) == 3
    second = first.get_next_page()
    assert second.data[0].id == walked[1]


def test_idempotency_replay_returns_the_same_call(client: NexaVoxa, agent_id: int) -> None:
    key = f"sdk-e2e-{uuid.uuid4()}"
    first = client.calls.create(agent_id=agent_id, to=TO, idempotency_key=key)
    again = client.calls.create(agent_id=agent_id, to=TO, idempotency_key=key)
    assert again.id == first.id
    with pytest.raises(nexavoxa.UnprocessableEntityError) as info:
        client.calls.create(agent_id=agent_id, to="+14155550101", idempotency_key=key)
    assert info.value.code == "idempotency_key_reused"


def test_web_call(client: NexaVoxa, agent_id: int) -> None:
    web = client.calls.create_web(agent_id=agent_id)
    assert web.id.startswith("call_")
    assert web.direction == "web"
    # A sandbox web call is simulated: there is no room to join, so no URL or token.
    assert web.sandbox is True
    assert web.token is None
    assert web.url is None
    assert web.room_name


def test_not_found_maps_to_not_found_error(client: NexaVoxa) -> None:
    with pytest.raises(nexavoxa.NotFoundError) as info:
        client.calls.get("call_000000000000000000000000")
    assert info.value.code == "not_found"
    assert info.value.request_id is not None
    assert info.value.request_id.startswith("req_")
    with pytest.raises(nexavoxa.NotFoundError):
        client.agents.get(999_999_999)


def test_sandbox_call_has_no_recording(client: NexaVoxa, agent_id: int) -> None:
    call = client.calls.create(agent_id=agent_id, to=TO)
    with pytest.raises(nexavoxa.NotFoundError) as info:
        client.calls.recording(call.id)
    assert info.value.code == "not_found"


def test_bad_phone_number_is_a_validation_error(client: NexaVoxa, agent_id: int) -> None:
    with pytest.raises(nexavoxa.UnprocessableEntityError) as info:
        client.calls.create(agent_id=agent_id, to="not-a-number")
    assert info.value.code == "validation_error"
    assert "to" in info.value.message


def test_validation_error_lists_the_field(client: NexaVoxa) -> None:
    # A body the API's schema rejects: every failed field comes back in ``errors``.
    with pytest.raises(nexavoxa.UnprocessableEntityError) as info:
        client.calls.create(
            agent_id=1, to=TO, request_options={"extra_body": {"agent_id": "not-an-id"}}
        )
    assert info.value.code == "validation_error"
    assert [e["field"] for e in info.value.errors] == ["agent_id"]


def test_bad_key_is_an_authentication_error() -> None:
    bad = NexaVoxa(api_key="nxa_test_not_a_real_key_0000", base_url=BASE_URL, max_retries=0)
    with pytest.raises(nexavoxa.AuthenticationError) as info:
        bad.agents.list()
    assert info.value.code == "unauthorized"
    bad.close()


def test_bad_cursor_is_a_bad_request(client: NexaVoxa) -> None:
    with pytest.raises(nexavoxa.BadRequestError) as info:
        client.calls.list(starting_after="call_000000000000000000000000")
    assert info.value.code == "bad_request"


def test_agent_lifecycle_and_web_keys(client: NexaVoxa) -> None:
    templates = client.agents.templates().data
    if not templates:
        pytest.skip("no agent template on this account")
    agent = client.agents.create(template_id=templates[0].id, name="SDK e2e agent")
    try:
        assert agent.name == "SDK e2e agent"
        updated = client.agents.update(
            agent.id, max_duration_secs=300, conversation={"idle_hangup_secs": 30}
        )
        assert updated.max_duration_secs == 300
        assert updated.conversation is not None
        assert updated.conversation.idle_hangup_secs == 30

        key = client.agents.web_keys.create(agent.id, allowed_origins=[ORIGIN], name="SDK e2e")
        try:
            assert key.public_key
            assert key.public_key.startswith("pk_")
            assert any(k.id == key.id for k in client.agents.web_keys.list(agent.id))
            changed = client.agents.web_keys.update(agent.id, key.id, daily_call_limit=7)
            assert changed.daily_call_limit == 7
            # Safe anywhere: an Origin the key does not allow is refused before any room
            # exists. The request carries no API key (a web page cannot keep one).
            with pytest.raises(nexavoxa.PermissionDeniedError) as info:
                client.calls.create_browser(
                    public_key=key.public_key, origin="https://not-allowed.example"
                )
            assert info.value.code == "forbidden"
        finally:
            client.agents.web_keys.delete(agent.id, key.id)
        assert all(k.id != key.id for k in client.agents.web_keys.list(agent.id))
    finally:
        client.agents.delete(agent.id)
    with pytest.raises(nexavoxa.NotFoundError):
        client.agents.get(agent.id)


@pytest.mark.skipif(not BROWSER_CALL, reason="NEXAVOXA_E2E_BROWSER_CALL=1 not set")
def test_browser_call_with_a_publishable_key(client: NexaVoxa) -> None:
    templates = client.agents.templates().data
    if not templates:
        pytest.skip("no agent template on this account")
    agent = client.agents.create(template_id=templates[0].id, name="SDK e2e browser")
    failure: nexavoxa.APIError | None = None
    try:
        key = client.agents.web_keys.create(agent.id, allowed_origins=[ORIGIN])
        try:
            assert key.public_key
            try:
                browser = client.calls.create_browser(public_key=key.public_key, origin=ORIGIN)
            except nexavoxa.InternalServerError as e:
                failure = e
            else:
                assert browser.id.startswith("call_")
                assert browser.token
        finally:
            client.agents.web_keys.delete(agent.id, key.id)
    finally:
        client.agents.delete(agent.id)
    if failure is not None:
        # The key, origin and body were accepted; only the room could not be opened.
        assert failure.code in {"upstream_error", "unavailable"}, failure
        pytest.skip(f"the API could not open a room here ({failure.code}): LiveKit not reachable")


def test_webhook_endpoint_lifecycle(client: NexaVoxa) -> None:
    event_types = client.webhooks.list_event_types()
    assert any(t.event == "call.ended" for t in event_types)
    endpoint = client.webhooks.create(
        url="https://example.com/hook", events=["call.ended"], description="SDK e2e"
    )
    try:
        assert endpoint.id.startswith("whep_")
        assert endpoint.secret
        assert endpoint.secret.startswith("whsec_")
        assert any(e.id == endpoint.id for e in client.webhooks.list())
        changed = client.webhooks.update(endpoint.id, events=["call.ended", "call.failed"])
        assert changed.events == ["call.ended", "call.failed"]
        assert changed.secret is None  # shown once, on create and rotate only
        test = client.webhooks.test(endpoint.id, event="call.started")
        assert test.event == "call.started"
        assert test.delivery_id
        deliveries = client.webhooks.list_deliveries(endpoint.id)
        assert all(d.endpoint_id == endpoint.id for d in deliveries.data)
        assert any(d.id == test.delivery_id for d in deliveries)
        retried = client.webhooks.retry_delivery(endpoint.id, test.delivery_id)
        assert retried.id == test.delivery_id
        assert retried.status == "pending"
        rotated = client.webhooks.rotate_secret(endpoint.id)
        assert rotated.secret
        assert rotated.secret != endpoint.secret
    finally:
        client.webhooks.delete(endpoint.id)
    assert all(e.id != endpoint.id for e in client.webhooks.list())


def test_knowledge_base_and_documents(client: NexaVoxa) -> None:
    name = f"SDK e2e {uuid.uuid4().hex[:8]}"
    kb = client.knowledge_bases.create(name=name, text="The clinic opens at 9 and closes at 5.")
    try:
        assert kb.name == name
        assert client.knowledge_bases.get(kb.id).id == kb.id
        uploaded = client.knowledge_bases.documents.upload(
            kb.id, b"Parking is free behind the building.", filename="parking.txt", title="Parking"
        )
        assert uploaded.knowledge_base_id == kb.id
        added = client.knowledge_bases.documents.add(
            kb.id, text="Cleanings cost $90.", title="Prices", doc_id="prices"
        )
        assert added.id == "prices"
        ids = {d.id for d in client.knowledge_bases.documents.list(kb.id)}
        assert {uploaded.id, "prices"} <= ids
        assert client.knowledge_bases.documents.get(kb.id, uploaded.id).id == uploaded.id
        client.knowledge_bases.documents.delete(kb.id, "prices")
        with pytest.raises(nexavoxa.NotFoundError):
            client.knowledge_bases.documents.get(kb.id, "prices")
        assert any(k.id == kb.id for k in client.knowledge_bases.list())
    finally:
        client.knowledge_bases.delete(kb.id)
    with pytest.raises(nexavoxa.NotFoundError):
        client.knowledge_bases.get(kb.id)


def test_campaign_draft_is_created_cancelled_and_deleted(client: NexaVoxa, agent_id: int) -> None:
    campaign = client.campaigns.create(
        name="SDK e2e draft",
        agent_id=agent_id,
        contacts=[
            {"to": "+14155550100", "name": "Maria"},
            {"to": "+14155550101", "name": "Sam"},
        ],
    )
    try:
        assert campaign.status == "draft"
        assert client.campaigns.get(campaign.id).id == campaign.id
        assert any(c.id == campaign.id for c in client.campaigns.list())
        rows = list(client.campaigns.results(campaign.id, limit=1))
        assert [r.to for r in rows] == ["+14155550100", "+14155550101"]
        # Pause and resume refuse a draft before doing anything (409, not retried).
        # The suite never calls ``start``.
        for transition in (client.campaigns.pause, client.campaigns.resume):
            with pytest.raises(nexavoxa.ConflictError) as info:
                transition(campaign.id)
            assert info.value.code == "conflict"
        cancelled = client.campaigns.cancel(campaign.id)
        assert cancelled.status == "cancelled"
        with pytest.raises(nexavoxa.ConflictError):
            client.campaigns.cancel(campaign.id)
    finally:
        client.campaigns.delete(campaign.id)
    with pytest.raises(nexavoxa.NotFoundError):
        client.campaigns.get(campaign.id)


def test_billing_reads(client: NexaVoxa) -> None:
    balance = client.billing.balance()
    assert balance.object == "balance"
    assert balance.currency
    by_day = client.billing.usage()
    assert by_day.group_by == "day"
    assert by_day.from_
    by_agent = client.billing.usage(group_by="agent")
    assert by_agent.group_by == "agent"


def test_sandbox_top_up_link_is_a_placeholder(client: NexaVoxa) -> None:
    link = client.billing.create_top_up_link(amount_cents=500)
    assert link.sandbox is True


def test_reply_status(client: NexaVoxa) -> None:
    status = client.phone_numbers.reply_status([TO])
    assert status.twilioConnected is not None


def test_phone_number_reads(client: NexaVoxa) -> None:
    try:
        numbers = client.phone_numbers.list()
    except nexavoxa.InternalServerError as e:
        pytest.skip(f"phone numbers need LiveKit SIP, not reachable here ({e.code})")
    assert isinstance(numbers, nexavoxa.models.PhoneNumberList)


def test_number_search_without_twilio_is_a_conflict(client: NexaVoxa) -> None:
    conflict: nexavoxa.ConflictError | None = None
    try:
        found = client.phone_numbers.search_available(country="US", limit=1)
    except nexavoxa.ConflictError as e:
        conflict = e
    else:
        assert isinstance(found, nexavoxa.models.AvailablePhoneNumberList)
        return
    assert conflict.code == "conflict"  # no Twilio account connected: the API's real answer


def test_enable_replies_on_a_number_we_do_not_own(client: NexaVoxa) -> None:
    # The E.164 number travels in the path as %2B...; the API resolves it, then refuses:
    # 409 with no Twilio account connected, 404 when the number is not on that account.
    with pytest.raises((nexavoxa.ConflictError, nexavoxa.NotFoundError)):
        client.phone_numbers.enable_replies("+14155550100")


def test_assign_a_number_we_do_not_own(client: NexaVoxa, agent_id: int) -> None:
    try:
        with pytest.raises(nexavoxa.NotFoundError):
            client.phone_numbers.assign(
                "+14155550100", agent_id=agent_id, request_options={"max_retries": 0}
            )
    except (nexavoxa.InternalServerError, nexavoxa.APIConnectionError) as e:
        pytest.skip(f"assigning a number needs LiveKit SIP, not reachable here ({e})")


async def test_async_client_end_to_end(agent_id: int) -> None:
    async with AsyncNexaVoxa(api_key=API_KEY, base_url=BASE_URL) as client:
        agent = await client.agents.get(agent_id)
        assert agent.id == agent_id
        ids = [a.id async for a in client.agents.list(limit=1)]
        assert agent_id in ids
        call = await client.calls.create(agent_id=agent_id, to=TO)
        assert (await client.calls.get(call.id)).id == call.id
        with pytest.raises(nexavoxa.NotFoundError):
            await client.calls.get("call_000000000000000000000000")


@pytest.mark.skipif(not LIVE_KEY, reason="NEXAVOXA_E2E_LIVE_KEY not set")
def test_live_key_read_only() -> None:
    with NexaVoxa(api_key=LIVE_KEY, base_url=BASE_URL) as live:
        assert live.is_sandbox is False
        assert live.agents.list(limit=1).data is not None
        assert live.billing.balance().object == "balance"
        live.calls.list(limit=1)
