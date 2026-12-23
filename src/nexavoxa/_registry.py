"""Every API operation this library calls, and the method that calls it.

The resource methods look their HTTP method, path and idempotency rule up here by name,
so this table is what the library actually does, not a description of it. The contract
test (``tests/test_contract.py``) checks it against the published OpenAPI document both
ways: every operation in the document has exactly one entry, and every entry is in the
document. An endpoint added to the API without a method here fails that test.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Operation:
    #: The method that calls it, from the client: ``"agents.web_keys.create"``.
    name: str
    method: str
    #: The path template, as in the OpenAPI document.
    path: str
    #: The API accepts an ``Idempotency-Key`` here; one is sent on every attempt.
    idempotent: bool = False
    #: A paged list (``limit``/``starting_after``, ``has_more``).
    paged: bool = False
    #: Where the next page starts when the API sends no ``next_starting_after``: after this
    #: field of the page's last item. ``None``: the cursor is a place in the list, not a
    #: field (conversations), so there is nothing to fall back on.
    cursor: str | None = "id"
    #: Sends the API key. False only for the browser-call route (publishable key).
    auth: bool = True
    #: The answer is a ``text/event-stream`` (``calls.events``).
    stream: bool = False


_OPERATIONS: tuple[Operation, ...] = (
    # Agents
    Operation("agents.create", "POST", "/v1/agents", idempotent=True),
    Operation("agents.list", "GET", "/v1/agents", paged=True),
    Operation("agents.templates", "GET", "/v1/agents/templates"),
    Operation("agents.options", "GET", "/v1/agents/options"),
    Operation("agents.get", "GET", "/v1/agents/{agent_id}"),
    Operation("agents.update", "PATCH", "/v1/agents/{agent_id}", idempotent=True),
    Operation("agents.delete", "DELETE", "/v1/agents/{agent_id}"),
    Operation("agents.web_keys.create", "POST", "/v1/agents/{agent_id}/web-keys", idempotent=True),
    Operation("agents.web_keys.list", "GET", "/v1/agents/{agent_id}/web-keys"),
    Operation(
        "agents.web_keys.update",
        "PATCH",
        "/v1/agents/{agent_id}/web-keys/{key_id}",
        idempotent=True,
    ),
    Operation("agents.web_keys.delete", "DELETE", "/v1/agents/{agent_id}/web-keys/{key_id}"),
    # Calls
    Operation("calls.create", "POST", "/v1/calls", idempotent=True),
    Operation("calls.list", "GET", "/v1/calls", paged=True),
    Operation("calls.get", "GET", "/v1/calls/{call_id}"),
    Operation("calls.erase", "DELETE", "/v1/calls/{call_id}"),
    Operation("calls.recording", "GET", "/v1/calls/{call_id}/recording"),
    Operation("calls.set_outcome", "PATCH", "/v1/calls/{call_id}/outcome", idempotent=True),
    Operation("calls.create_web", "POST", "/v1/calls/web", idempotent=True),
    Operation("calls.create_browser", "POST", "/v1/calls/web/browser", auth=False),
    # Calls in progress
    Operation("calls.events", "GET", "/v1/calls/{call_id}/events", stream=True),
    Operation("calls.end", "POST", "/v1/calls/{call_id}/end", idempotent=True),
    Operation("calls.mute", "POST", "/v1/calls/{call_id}/mute", idempotent=True),
    Operation("calls.unmute", "POST", "/v1/calls/{call_id}/unmute", idempotent=True),
    Operation("calls.say", "POST", "/v1/calls/{call_id}/say", idempotent=True),
    Operation("calls.transfer", "POST", "/v1/calls/{call_id}/transfer", idempotent=True),
    # Campaigns
    Operation("campaigns.create", "POST", "/v1/campaigns", idempotent=True),
    Operation("campaigns.list", "GET", "/v1/campaigns", paged=True),
    Operation("campaigns.get", "GET", "/v1/campaigns/{campaign_id}"),
    Operation("campaigns.delete", "DELETE", "/v1/campaigns/{campaign_id}"),
    Operation("campaigns.start", "POST", "/v1/campaigns/{campaign_id}/start", idempotent=True),
    Operation("campaigns.pause", "POST", "/v1/campaigns/{campaign_id}/pause", idempotent=True),
    Operation("campaigns.resume", "POST", "/v1/campaigns/{campaign_id}/resume", idempotent=True),
    Operation("campaigns.cancel", "POST", "/v1/campaigns/{campaign_id}/cancel", idempotent=True),
    Operation(
        "campaigns.results",
        "GET",
        "/v1/campaigns/{campaign_id}/results",
        paged=True,
        cursor="to",
    ),
    # Phone numbers
    Operation("phone_numbers.list", "GET", "/v1/phone-numbers"),
    Operation("phone_numbers.register", "POST", "/v1/phone-numbers", idempotent=True),
    Operation("phone_numbers.search_available", "GET", "/v1/phone-numbers/available"),
    Operation("phone_numbers.purchase", "POST", "/v1/phone-numbers/purchase", idempotent=True),
    Operation(
        "phone_numbers.assign",
        "POST",
        "/v1/phone-numbers/{number_id}/assign",
        idempotent=True,
    ),
    Operation("phone_numbers.reply_status", "GET", "/v1/phone-numbers/replies"),
    Operation(
        "phone_numbers.enable_replies",
        "POST",
        "/v1/phone-numbers/{number_id}/enable-replies",
        idempotent=True,
    ),
    Operation("phone_numbers.get", "GET", "/v1/phone-numbers/{number_id}"),
    Operation("phone_numbers.update", "PATCH", "/v1/phone-numbers/{number_id}", idempotent=True),
    Operation("phone_numbers.delete", "DELETE", "/v1/phone-numbers/{number_id}"),
    Operation(
        "phone_numbers.unassign",
        "POST",
        "/v1/phone-numbers/{number_id}/unassign",
        idempotent=True,
    ),
    Operation(
        "phone_numbers.rotate_inbound_config_secret",
        "POST",
        "/v1/phone-numbers/{number_id}/inbound-config/rotate-secret",
        idempotent=True,
    ),
    Operation(
        "phone_numbers.test_inbound_config",
        "POST",
        "/v1/phone-numbers/{number_id}/inbound-config/test",
        idempotent=True,
    ),
    # SIP trunks (outbound)
    Operation("sip_trunks.list", "GET", "/v1/sip-trunks"),
    Operation("sip_trunks.create", "POST", "/v1/sip-trunks", idempotent=True),
    Operation("sip_trunks.get", "GET", "/v1/sip-trunks/{trunk_id}"),
    Operation("sip_trunks.delete", "DELETE", "/v1/sip-trunks/{trunk_id}"),
    # Contacts
    Operation("contacts.list", "GET", "/v1/contacts", paged=True),
    Operation("contacts.create", "POST", "/v1/contacts", idempotent=True),
    Operation("contacts.get", "GET", "/v1/contacts/{contact_id}"),
    Operation("contacts.update", "PATCH", "/v1/contacts/{contact_id}", idempotent=True),
    Operation("contacts.delete", "DELETE", "/v1/contacts/{contact_id}"),
    # Messages
    Operation("messages.list", "GET", "/v1/messages", paged=True),
    Operation("messages.send", "POST", "/v1/messages", idempotent=True),
    # A fixed path next to /v1/messages/{message_id}: messages.get refuses an id that is not
    # a number, so it can never be sent here.
    Operation("messages.opt_out_status", "GET", "/v1/messages/opt-out-status"),
    Operation("messages.get", "GET", "/v1/messages/{message_id}"),
    # Conversations
    Operation("conversations.list", "GET", "/v1/conversations", paged=True, cursor=None),
    # The conversation itself is returned; its items are the paged part.
    Operation(
        "conversations.get",
        "GET",
        "/v1/conversations/{conversation_id}",
        paged=True,
        cursor=None,
    ),
    Operation(
        "conversations.mark_read",
        "POST",
        "/v1/conversations/{conversation_id}/read",
        idempotent=True,
    ),
    Operation(
        "conversations.reply",
        "POST",
        "/v1/conversations/{conversation_id}/reply",
        idempotent=True,
    ),
    # Knowledge bases
    Operation("knowledge_bases.create", "POST", "/v1/knowledge-bases", idempotent=True),
    Operation("knowledge_bases.list", "GET", "/v1/knowledge-bases", paged=True),
    Operation("knowledge_bases.get", "GET", "/v1/knowledge-bases/{kb_id}"),
    Operation("knowledge_bases.delete", "DELETE", "/v1/knowledge-bases/{kb_id}"),
    Operation(
        "knowledge_bases.documents.list",
        "GET",
        "/v1/knowledge-bases/{kb_id}/documents",
        paged=True,
    ),
    Operation(
        "knowledge_bases.documents.add",
        "POST",
        "/v1/knowledge-bases/{kb_id}/documents",
        idempotent=True,
    ),
    Operation(
        "knowledge_bases.documents.upload",
        "POST",
        "/v1/knowledge-bases/{kb_id}/documents/upload",
        idempotent=True,
    ),
    Operation(
        "knowledge_bases.documents.get", "GET", "/v1/knowledge-bases/{kb_id}/documents/{doc_id}"
    ),
    Operation(
        "knowledge_bases.documents.delete",
        "DELETE",
        "/v1/knowledge-bases/{kb_id}/documents/{doc_id}",
    ),
    # Webhooks
    Operation("webhooks.create", "POST", "/v1/webhook-endpoints", idempotent=True),
    Operation("webhooks.list", "GET", "/v1/webhook-endpoints"),
    Operation("webhooks.list_event_types", "GET", "/v1/webhook-endpoints/events"),
    Operation("webhooks.update", "PATCH", "/v1/webhook-endpoints/{endpoint_id}", idempotent=True),
    Operation("webhooks.delete", "DELETE", "/v1/webhook-endpoints/{endpoint_id}"),
    Operation(
        "webhooks.list_deliveries",
        "GET",
        "/v1/webhook-endpoints/{endpoint_id}/deliveries",
        paged=True,
    ),
    Operation(
        "webhooks.retry_delivery",
        "POST",
        "/v1/webhook-endpoints/{endpoint_id}/deliveries/{delivery_id}/retry",
        idempotent=True,
    ),
    Operation(
        "webhooks.rotate_secret",
        "POST",
        "/v1/webhook-endpoints/{endpoint_id}/rotate-secret",
        idempotent=True,
    ),
    Operation("webhooks.test", "POST", "/v1/webhook-endpoints/{endpoint_id}/test", idempotent=True),
    # Billing
    Operation("billing.balance", "GET", "/v1/billing/balance"),
    Operation("billing.usage", "GET", "/v1/billing/usage"),
    Operation("billing.create_top_up_link", "POST", "/v1/billing/top-up-links", idempotent=True),
)

OPERATIONS: dict[str, Operation] = {op.name: op for op in _OPERATIONS}

#: Operations in the API's document that this library deliberately does not wrap.
EXCLUDED: dict[tuple[str, str], str] = {
    ("POST", "/v1/mcp"): (
        "The MCP endpoint is JSON-RPC 2.0 for AI assistants; point an MCP client at it."
    ),
}


def operation(name: str) -> Operation:
    return OPERATIONS[name]
