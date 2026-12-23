"""Typed responses.

Every model keeps fields it does not know (``extra="allow"``), so a field the API adds
later is readable as an attribute and in ``model_dump()`` instead of being an error. Field
names are the API's own (snake_case, plus the few camelCase ones the API sends). Times are
the API's ISO 8601 strings, in UTC.

Every field but an object's ``id`` is optional: when the API leaves one out, it is ``None``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, ClassVar, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

__all__ = [
    "Agent",
    "AgentAnalysis",
    "AgentCaptureField",
    "AgentConversation",
    "AgentGreeting",
    "AgentLlm",
    "AgentOptions",
    "AgentPrivacy",
    "AgentStt",
    "AgentTemplate",
    "AgentTemplateList",
    "AgentTts",
    "AgentVoicemail",
    "AutoReload",
    "AvailablePhoneNumber",
    "AvailablePhoneNumberList",
    "Balance",
    "Call",
    "CallAction",
    "CallCost",
    "CallCostLine",
    "CallErasure",
    "CallEvent",
    "CallOutcome",
    "CallRecording",
    "Campaign",
    "CampaignProgress",
    "CampaignResult",
    "CapturedData",
    "Contact",
    "Conversation",
    "ConversationCall",
    "ConversationContact",
    "ConversationItem",
    "ConversationItemList",
    "ConversationLastItem",
    "ConversationNote",
    "DocumentError",
    "EnableRepliesResult",
    "InboundConfigTestResult",
    "KnowledgeBase",
    "KnowledgeBaseDocument",
    "ListObject",
    "Message",
    "MessageError",
    "MissedCall",
    "NexaVoxaModel",
    "NumberCapabilities",
    "OptOutStatus",
    "PhoneNumber",
    "PhoneNumberList",
    "PurchasedPhoneNumber",
    "ReplyChannel",
    "ReplyNumberStatus",
    "ReplyStatus",
    "SentimentScore",
    "SipTrunk",
    "SipTrunkList",
    "TopUpLink",
    "TranscriptEntry",
    "Usage",
    "UsageItem",
    "WebCall",
    "WebCallKey",
    "WebCallKeyList",
    "WebhookDelivery",
    "WebhookEndpoint",
    "WebhookEndpointList",
    "WebhookEvent",
    "WebhookEventType",
    "WebhookEventTypeList",
    "WebhookTestResult",
]

T = TypeVar("T", bound="NexaVoxaModel")


class NexaVoxaModel(BaseModel):
    """Base of every response object: unknown fields are kept, never an error."""

    model_config: ClassVar[ConfigDict] = ConfigDict(
        extra="allow", populate_by_name=True, protected_namespaces=()
    )

    _request_id: str | None = PrivateAttr(default=None)

    @property
    def request_id(self) -> str | None:
        """The ``X-Request-Id`` of the response this came from (``None`` if nested)."""
        return self._request_id

    def to_dict(self) -> dict[str, Any]:
        """The object as the API sent it (JSON types, API field names, unknown fields kept)."""
        return self.model_dump(mode="json", by_alias=True, exclude_unset=True)


class ListObject(NexaVoxaModel, Generic[T]):
    """A list the API returns whole (not paged). Iterating it iterates ``data``."""

    object: str | None = None
    data: list[T] = []

    def __iter__(self) -> Iterator[T]:  # type: ignore[override]  # pyright: ignore[reportIncompatibleMethodOverride]
        """Iterate the items (``data``), not the model's fields."""
        return iter(self.data)

    def __len__(self) -> int:
        return len(self.data)

    def __getitem__(self, index: int) -> T:
        return self.data[index]


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------


class AgentGreeting(NexaVoxaModel):
    mode: str | None = None
    """``enabled``, ``after_caller`` or ``disabled``."""
    interruptible: bool | None = None


class AgentLlm(NexaVoxaModel):
    provider: str | None = None
    model: str | None = None
    temperature: float | None = None


class AgentStt(NexaVoxaModel):
    provider: str | None = None
    model: str | None = None
    language: str | None = None
    keyterms: list[str] | None = None


class AgentTts(NexaVoxaModel):
    provider: str | None = None
    model: str | None = None
    voice: str | None = None
    speed: float | None = None
    language: str | None = None
    pronunciation_hints: dict[str, Any] | None = None
    emotive: bool | None = None
    normalize: bool | None = None


class AgentConversation(NexaVoxaModel):
    eagerness: str | None = None
    min_speech_secs: float | None = None
    idle_hangup_secs: int | None = None
    ambient_sound: str | None = None
    thinking_sound: str | None = None


class AgentVoicemail(NexaVoxaModel):
    detection: bool | None = None
    outbound_only: bool | None = None
    mode: str | None = None
    action: str | None = None
    message: str | None = None
    message_mode: str | None = None
    prompt: str | None = None
    transfer_number: str | None = None


class AgentPrivacy(NexaVoxaModel):
    recording: bool | None = None
    redaction: str | None = None
    """``off``, ``pci`` or ``full``."""
    zero_retention: bool | None = None


class AgentAnalysis(NexaVoxaModel):
    summary: bool | None = None
    sentiment: bool | None = None


class AgentCaptureField(NexaVoxaModel):
    key: str | None = None
    label: str | None = None
    type: str | None = None
    source: str | None = None
    enabled: bool | None = None
    confirm: bool | None = None
    required: bool | None = None


class Agent(NexaVoxaModel):
    """A voice agent."""

    id: int
    object: str | None = None
    name: str | None = None
    instructions: str | None = None
    welcome_message: str | None = None
    language: str | None = None
    voice: str | None = None
    max_duration_secs: int | None = None
    knowledge_base_id: str | None = None
    greeting: AgentGreeting | None = None
    llm: AgentLlm | None = None
    stt: AgentStt | None = None
    tts: AgentTts | None = None
    realtime_options: dict[str, Any] | None = None
    conversation: AgentConversation | None = None
    voicemail: AgentVoicemail | None = None
    privacy: AgentPrivacy | None = None
    analysis: AgentAnalysis | None = None
    tools: list[dict[str, Any]] | None = None
    capture_fields: list[AgentCaptureField] | None = None
    created_at: str | None = None
    updated_at: str | None = None


class AgentTemplate(NexaVoxaModel):
    """A template to copy with ``agents.create(template_id=...)``."""

    id: int
    object: str | None = None
    name: str | None = None
    welcome_message: str | None = None
    language: str | None = None


class AgentTemplateList(ListObject[AgentTemplate]):
    pass


class AgentOptions(NexaVoxaModel):
    """Providers, models, voices and languages an agent can use.

    Each ``*_providers`` value is a dict keyed by provider name; see the API reference for
    the keys of each entry (``models``, ``voices``, ``languages``, ...).
    """

    object: str | None = None
    llm_providers: dict[str, Any] | None = None
    stt_providers: dict[str, Any] | None = None
    tts_providers: dict[str, Any] | None = None
    realtime_options: dict[str, Any] | None = None
    greeting_modes: list[str] | None = None


class WebCallKey(NexaVoxaModel):
    """A publishable key (``pk_...``) for browser calls to one agent."""

    id: int
    object: str | None = None
    agent_id: int | None = None
    name: str | None = None
    public_key: str | None = None
    allowed_origins: list[str] | None = None
    enabled: bool | None = None
    daily_call_limit: int | None = None
    max_concurrent: int | None = None
    captcha_enabled: bool | None = None
    turnstile_site_key: str | None = None
    turnstile_secret: str | None = None
    """Write-only: reads show it masked."""
    created_at: str | None = None
    updated_at: str | None = None
    last_used_at: str | None = None


class WebCallKeyList(ListObject[WebCallKey]):
    pass


# ---------------------------------------------------------------------------
# Calls
# ---------------------------------------------------------------------------


class CallOutcome(NexaVoxaModel):
    value: str | None = None
    """``booked``, ``follow_up``, ``answered``, ``transferred``, ``not_relevant`` or
    ``no_engagement``."""
    detail: str | None = None
    source: str | None = None
    """``model`` (the agent's own classification) or ``owner`` (set through the API)."""
    set_at: str | None = None


class TranscriptEntry(NexaVoxaModel):
    role: str | None = None
    """``assistant`` (the agent) or ``user`` (the other party)."""
    content: str | None = None
    at: str | None = None


class SentimentScore(NexaVoxaModel):
    label: str | None = None
    score: float | None = None
    text: str | None = None
    reason: str | None = None
    t_offset: float | None = None


class CapturedData(NexaVoxaModel):
    id: int | None = None
    status: str | None = None
    data: dict[str, Any] | None = None
    created_at: str | None = None


class CallCostLine(NexaVoxaModel):
    component: str | None = None
    units: float | None = None
    unit: str | None = None
    cents: float | None = None


class CallCost(NexaVoxaModel):
    total_cents: float | None = None
    currency: str | None = None
    billed: bool | None = None
    breakdown: list[CallCostLine] | None = None


class Call(NexaVoxaModel):
    """A phone or browser call.

    Lists carry the summary fields; ``calls.get`` adds ``summary``, ``sentiment``,
    ``transcript``, ``captured``, ``cost``, ``contact_name``, ``variables`` and ``overrides``.
    """

    id: str
    object: str | None = None
    status: str | None = None
    """``queued``, ``in_progress``, ``completed`` or ``failed``."""
    direction: str | None = None
    """``outbound``, ``inbound`` or ``web``."""
    agent_id: int | None = None
    to: str | None = None
    from_trunk_id: str | None = None
    room_name: str | None = None
    started_at: str | None = None
    ended_at: str | None = None
    duration_secs: float | None = None
    cost_cents: float | None = None
    has_recording: bool | None = None
    outcome: CallOutcome | None = None
    disconnect_reason: str | None = None
    error: str | None = None
    metadata: dict[str, Any] | None = None
    created_at: str | None = None
    summary: str | None = None
    sentiment: list[SentimentScore] | None = None
    transcript: list[TranscriptEntry] | None = None
    captured: list[CapturedData] | None = None
    cost: CallCost | None = None
    contact_name: str | None = None
    variables: dict[str, Any] | None = None
    overrides: dict[str, Any] | None = None


class CallErasure(NexaVoxaModel):
    """What ``calls.erase`` removed. The call record and its cost are kept."""

    id: str
    object: str | None = None
    erased: bool | None = None
    recordings: int | None = None
    deliveries: int | None = None


class CallRecording(NexaVoxaModel):
    """A short-lived link to a call's recording. Fetch it before ``expires_at``."""

    object: str | None = None
    call_id: str | None = None
    url: str | None = None
    expires_at: str | None = None
    content_type: str | None = None


class WebCall(NexaVoxaModel):
    """A browser call: join LiveKit room ``room_name`` at ``url`` with ``token``."""

    id: str
    object: str | None = None
    direction: str | None = None
    status: str | None = None
    agent_id: int | None = None
    url: str | None = None
    token: str | None = None
    expires_at: str | None = None
    room_name: str | None = None
    sandbox: bool | None = None


class CallAction(NexaVoxaModel):
    """A command sent to a live call (``end``, ``mute``, ``unmute``, ``say``, ``transfer``).

    ``status`` is ``done`` for ``mute`` and ``unmute``; ``started`` for the others, which have
    only begun when the API answers. How a ``transfer`` went is a ``call.transfer`` event on
    ``calls.events``.
    """

    id: str
    """The command's id (``cmd_...``)."""
    object: str | None = None
    call_id: str | None = None
    action: str | None = None
    status: str | None = None
    agent_muted: bool | None = None
    caller_muted: bool | None = None
    sandbox: bool | None = None


class CallEvent(NexaVoxaModel):
    """One event from ``calls.events``: what just happened on a live call.

    ``event`` says what ``data`` holds: ``call.status``, ``transcript``, ``agent.state``,
    ``tool.started``, ``tool.finished``, ``mute.changed``, ``call.transfer``,
    ``command.result`` or ``call.ended`` (always the last). New kinds can be added: skip
    one you do not know.
    """

    id: str | None = None
    """The id to resume after (``Last-Event-ID``). ``None`` for an event of the API's own,
    which can't be resumed from."""
    object: str | None = None
    event: str | None = None
    call_id: str | None = None
    created_at: str | None = None
    data: dict[str, Any] | None = None


# ---------------------------------------------------------------------------
# Campaigns
# ---------------------------------------------------------------------------


class CampaignProgress(NexaVoxaModel):
    total: int | None = None
    queued: int | None = None
    in_progress: int | None = None
    completed: int | None = None
    failed: int | None = None
    cancelled: int | None = None


class Campaign(NexaVoxaModel):
    id: int
    object: str | None = None
    name: str | None = None
    agent_id: int | None = None
    from_trunk_id: str | None = None
    status: str | None = None
    scheduled_at: str | None = None
    created_at: str | None = None
    max_concurrent_calls: int | None = None
    max_retries: int | None = None
    sandbox: bool | None = None
    progress: CampaignProgress | None = None


class CampaignResult(NexaVoxaModel):
    """One contact of a campaign and how it went."""

    to: str
    name: str | None = None
    status: str | None = None
    attempts: int | None = None
    call_id: str | None = None
    outcome: str | None = None
    last_attempt_at: str | None = None


# ---------------------------------------------------------------------------
# Phone numbers
# ---------------------------------------------------------------------------


class PhoneNumber(NexaVoxaModel):
    """An inbound number (a SIP trunk) and the agent its calls reach."""

    id: str
    object: str | None = None
    numbers: list[str] | None = None
    name: str | None = None
    agent_id: int | None = None
    dispatch_rule_id: str | None = None
    sip_uri: str | None = None
    provider: str | None = None
    status: str | None = None
    last_inbound_at: str | None = None
    inbound_config_url: str | None = None
    """The address asked which agent answers each inbound call, or ``None`` (off)."""
    inbound_config_last_error: str | None = None
    """Why the last request to ``inbound_config_url`` failed, if it did."""
    inbound_config_last_error_at: str | None = None
    inbound_config_secret: str | None = None
    """The secret that signs inbound config requests. Shown once: by
    ``phone_numbers.update`` when the webhook is first set, and by
    ``phone_numbers.rotate_inbound_config_secret``. Store it."""


class PhoneNumberList(ListObject[PhoneNumber]):
    pass


class NumberCapabilities(NexaVoxaModel):
    voice: bool | None = None
    sms: bool | None = None


class AvailablePhoneNumber(NexaVoxaModel):
    phone_number: str
    friendly_name: str | None = None
    locality: str | None = None
    region: str | None = None
    iso_country: str | None = None
    capabilities: NumberCapabilities | None = None


class AvailablePhoneNumberList(ListObject[AvailablePhoneNumber]):
    pass


class PurchasedPhoneNumber(NexaVoxaModel):
    """A bought number. ``wired`` false: it is yours, point it at ``sip_uri`` yourself.
    ``routing_error`` set: it is yours but not routed to the agent yet."""

    phone_number: str | None = None
    twilio_sid: str | None = None
    sip_trunk_id: str | None = None
    sip_uri: str | None = None
    wired: bool | None = None
    wiring_error: str | None = None
    agent_id: int | None = None
    routing_error: str | None = None


class ReplyNumberStatus(NexaVoxaModel):
    number: str | None = None
    display: str | None = None
    onTwilio: bool | None = None  # noqa: N815 (the API's own field name)
    repliesOn: bool | None = None  # noqa: N815


class ReplyStatus(NexaVoxaModel):
    twilioConnected: bool | None = None  # noqa: N815
    needsReconnect: bool | None = None  # noqa: N815
    available: bool | None = None
    items: list[ReplyNumberStatus] | None = None


class EnableRepliesResult(NexaVoxaModel):
    number: str | None = None
    display: str | None = None
    onTwilio: bool | None = None  # noqa: N815
    repliesOn: bool | None = None  # noqa: N815
    changed: bool | None = None


# ---------------------------------------------------------------------------
# SIP trunks
# ---------------------------------------------------------------------------


class SipTrunk(NexaVoxaModel):
    """An outbound SIP trunk: pass its ``id`` as ``from_trunk_id`` to place calls on it."""

    id: str
    object: str | None = None
    name: str | None = None
    address: str | None = None
    """Your provider's SIP host, e.g. ``example.pstn.twilio.com``."""
    numbers: list[str] | None = None
    auth_username: str | None = None
    has_password: bool | None = None
    """Whether a password is set. The password itself is never returned."""


class SipTrunkList(ListObject[SipTrunk]):
    pass


# ---------------------------------------------------------------------------
# Contacts
# ---------------------------------------------------------------------------


class Contact(NexaVoxaModel):
    """Someone who called, texted or wrote to you, or whom you added."""

    id: int
    object: str | None = None
    name: str | None = None
    display_name: str | None = None
    """Always set: the name, else the number, else the email address."""
    phone: str | None = None
    email: str | None = None
    status: str | None = None
    """``new``, ``active``, ``customer`` or ``lost``."""
    source: str | None = None
    """How they first reached you, e.g. ``call`` or ``manual``."""
    tags: list[str] | None = None
    sms_opted_out: bool | None = None
    """True after they replied STOP: ``messages.send`` refuses them."""
    sms_opted_out_at: str | None = None
    call_count: int | None = None
    first_seen_at: str | None = None
    last_seen_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    notes: str | None = None
    """Not in lists: ``contacts.get``, ``create`` and ``update`` return it."""
    created: bool | None = None
    """``contacts.create`` only: ``False`` when you already had this contact, which is then
    returned unchanged."""


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------


class MessageError(NexaVoxaModel):
    code: int | None = None
    """Twilio's error code, e.g. ``30007``, when Twilio gave one."""
    message: str | None = None


class Message(NexaVoxaModel):
    """A text message, or a message in a conversation (website chat, Facebook, Instagram)."""

    id: int
    object: str | None = None
    channel: str | None = None
    """``sms``, ``widget`` (your website chat), ``facebook`` or ``instagram``."""
    direction: str | None = None
    """``inbound`` (they sent it) or ``outbound`` (you did)."""
    from_: str | None = Field(default=None, alias="from")
    """The sender's number (the API's ``from``)."""
    to: str | None = None
    contact_id: int | None = None
    body: str | None = None
    """Empty once your data-retention period has removed the words."""
    status: str | None = None
    """``queued``, ``sent``, ``delivered`` or ``failed`` for a text you sent, ``received``
    for one you got."""
    error: MessageError | None = None
    """Why a text failed."""
    source: str | None = None
    """Who sent it, e.g. ``owner``, ``inbox``, an agent or a campaign."""
    sandbox: bool | None = None
    created_at: str | None = None


class OptOutStatus(NexaVoxaModel):
    """Whether a number replied STOP to you. Only they can undo it, by texting START."""

    object: str | None = None
    number: str | None = None
    opted_out: bool | None = None
    opted_out_at: str | None = None


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------


class ConversationContact(NexaVoxaModel):
    id: int | None = None
    name: str | None = None
    display_name: str | None = None
    phone: str | None = None
    email: str | None = None
    status: str | None = None
    sms_opted_out: bool | None = None


class ConversationLastItem(NexaVoxaModel):
    """The newest thing in a conversation, as ``conversations.list`` shows it."""

    type: str | None = None
    """``message``, ``call``, ``missed_call`` or ``note``."""
    channel: str | None = None
    direction: str | None = None
    preview: str | None = None
    created_at: str | None = None


class ReplyChannel(NexaVoxaModel):
    """A channel you can (or can't, and why) answer a conversation on."""

    channel: str | None = None
    can_reply: bool | None = None
    reason: str | None = None


class ConversationCall(NexaVoxaModel):
    """A call in a conversation. ``content_visible`` false: the summary, the caller's words
    and the recording are left out, as in the Call Log."""

    id: str | None = None
    """``None`` when ``calls.get`` would not show you this call."""
    agent_name: str | None = None
    duration_secs: float | None = None
    outcome: str | None = None
    content_visible: bool | None = None
    outcome_detail: str | None = None
    summary: str | None = None
    caller_said: str | None = None
    has_recording: bool | None = None


class MissedCall(NexaVoxaModel):
    id: int | None = None
    reason: str | None = None
    texted_back: bool | None = None


class ConversationNote(NexaVoxaModel):
    """A note your team wrote. It is never sent."""

    id: int | None = None
    body: str | None = None
    author: str | None = None


class ConversationItem(NexaVoxaModel):
    """One thing in a conversation, filled in under the name of its ``type``."""

    object: str | None = None
    type: str | None = None
    """``message``, ``call``, ``missed_call`` or ``note``."""
    created_at: str | None = None
    message: Message | None = None
    call: ConversationCall | None = None
    missed_call: MissedCall | None = None
    note: ConversationNote | None = None


class ConversationItemList(ListObject[ConversationItem]):
    """A page of a conversation's items, newest first.

    While ``has_more`` is true, pass ``next_starting_after`` to ``conversations.get`` as
    ``starting_after`` for the next page.
    """

    has_more: bool | None = None
    next_starting_after: str | None = None


class Conversation(NexaVoxaModel):
    """Everything between you and one contact. Its ``id`` is the contact's id."""

    id: int
    object: str | None = None
    contact: ConversationContact | None = None
    last_item: ConversationLastItem | None = None
    """In ``conversations.list`` only."""
    unread_count: int | None = None
    last_read_at: str | None = None
    read_up_to: str | None = None
    reply_channels: list[ReplyChannel] | None = None
    default_channel: str | None = None
    """Where ``conversations.reply`` answers when you name no channel."""
    items: ConversationItemList | None = None
    """``conversations.get`` only: one page of what is in it."""


# ---------------------------------------------------------------------------
# Knowledge bases
# ---------------------------------------------------------------------------


class DocumentError(NexaVoxaModel):
    code: str | None = None
    message: str | None = None


class KnowledgeBaseDocument(NexaVoxaModel):
    """A document: text, a web page (its id is its URL) or an uploaded file."""

    id: str
    object: str | None = None
    knowledge_base_id: str | None = None
    source: str | None = None
    title: str | None = None
    url: str | None = None
    filename: str | None = None
    status: str | None = None
    """``pending``, ``indexing``, ``ready`` or ``failed`` (see ``error``)."""
    error: DocumentError | None = None
    chars: int | None = None
    sandbox: bool | None = None
    created_at: str | None = None
    updated_at: str | None = None


class KnowledgeBase(NexaVoxaModel):
    id: str
    object: str | None = None
    name: str | None = None
    urls: list[str] | None = None
    document_count: int | None = None
    status: str | None = None
    status_counts: dict[str, int] | None = None
    documents: int | None = None
    created_at: str | None = None
    updated_at: str | None = None
    documents_detail: list[KnowledgeBaseDocument] | None = None
    """Sent by ``knowledge_bases.create`` only: the documents it made."""


# ---------------------------------------------------------------------------
# Webhooks
# ---------------------------------------------------------------------------


class WebhookEndpoint(NexaVoxaModel):
    id: str
    object: str | None = None
    url: str | None = None
    description: str | None = None
    events: list[str] | None = None
    active: bool | None = None
    disabled_reason: str | None = None
    consecutive_failures: int | None = None
    last_delivery_at: str | None = None
    last_success_at: str | None = None
    created_at: str | None = None
    secret: str | None = None
    """The signing secret (``whsec_...``). Only ``webhooks.create`` and
    ``webhooks.rotate_secret`` return it, once: store it."""


class WebhookEndpointList(ListObject[WebhookEndpoint]):
    events: list[str] | None = None
    """Every event name an endpoint can subscribe to."""


class WebhookEventType(NexaVoxaModel):
    event: str
    description: str | None = None


class WebhookEventTypeList(ListObject[WebhookEventType]):
    wildcard: str | None = None
    """Subscribe to this (``"*"``) for every event, including ones added later."""


class WebhookDelivery(NexaVoxaModel):
    id: str
    object: str | None = None
    endpoint_id: str | None = None
    event: str | None = None
    call_id: str | None = None
    status: str | None = None
    """``pending``, ``succeeded`` or ``failed``."""
    attempts: int | None = None
    response_status: int | None = None
    response_body: str | None = None
    last_error: str | None = None
    next_attempt_at: str | None = None
    delivered_at: str | None = None
    created_at: str | None = None
    payload: dict[str, Any] | None = None


class WebhookTestResult(NexaVoxaModel):
    delivery_id: str | None = None
    status: str | None = None
    event: str | None = None


class WebhookEvent(NexaVoxaModel):
    """A webhook delivery's body, as ``webhooks.verify`` returns it."""

    id: str | None = None
    object: str | None = None
    event: str | None = None
    """e.g. ``call.ended``. ``GET /v1/webhook-endpoints/events`` lists them all."""
    api_version: str | None = None
    created_at: str | None = None
    data: dict[str, Any] | None = None


class InboundConfigTestResult(NexaVoxaModel):
    """What ``phone_numbers.test_inbound_config`` sent your server and made of its answer.

    ``ok`` false: ``error`` says why, and the number's own agent would answer the call.
    """

    object: str | None = None
    ok: bool | None = None
    error: str | None = None
    agent_id: int | None = None
    """The agent that would answer."""
    contact_name: str | None = None
    variables: dict[str, Any] | None = None
    overrides: dict[str, Any] | None = None
    response_status: int | None = None
    """The HTTP status your server answered with."""
    duration_ms: float | None = None
    request: WebhookEvent | None = None
    """The signed sample request sent to your server (``data.test`` is true)."""


# ---------------------------------------------------------------------------
# Billing
# ---------------------------------------------------------------------------


class AutoReload(NexaVoxaModel):
    enabled: bool | None = None
    threshold_cents: int | None = None
    amount_cents: int | None = None


class Balance(NexaVoxaModel):
    object: str | None = None
    balance_cents: float | None = None
    currency: str | None = None
    free_credit_claimable_cents: float | None = None
    auto_reload: AutoReload | None = None
    exempt: bool | None = None


class UsageItem(NexaVoxaModel):
    date: str | None = None
    """By ``day``: the UTC day."""
    agent_id: int | None = None
    """By ``agent``: the agent (``None`` for charges no agent made)."""
    agent_name: str | None = None
    component: str | None = None
    calls: int | None = None
    minutes: float | None = None
    cents: float | None = None


class Usage(NexaVoxaModel):
    object: str | None = None
    from_: str | None = Field(default=None, alias="from")
    """The first UTC day (the API's ``from``)."""
    to: str | None = None
    group_by: str | None = None
    currency: str | None = None
    total_cents: float | None = None
    items: list[UsageItem] | None = None


class TopUpLink(NexaVoxaModel):
    """A card payment page that adds credit. A sandbox key gets a placeholder."""

    object: str | None = None
    url: str | None = None
    order_ref: str | None = None
    amount_cents: int | None = None
    currency: str | None = None
    expires_at: str | None = None
    sandbox: bool | None = None
