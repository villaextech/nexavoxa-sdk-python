from __future__ import annotations

from collections.abc import Mapping
from types import TracebackType
from typing import TypeVar

import httpx

from ._base_client import AsyncAPIClient, SyncAPIClient
from ._constants import DEFAULT_MAX_RETRIES, DEFAULT_TIMEOUT
from .resources import (
    AgentsResource,
    AsyncAgentsResource,
    AsyncBillingResource,
    AsyncCallsResource,
    AsyncCampaignsResource,
    AsyncContactsResource,
    AsyncConversationsResource,
    AsyncKnowledgeBasesResource,
    AsyncMessagesResource,
    AsyncPhoneNumbersResource,
    AsyncSipTrunksResource,
    AsyncWebhooksResource,
    BillingResource,
    CallsResource,
    CampaignsResource,
    ContactsResource,
    ConversationsResource,
    KnowledgeBasesResource,
    MessagesResource,
    PhoneNumbersResource,
    SipTrunksResource,
    WebhooksResource,
)

__all__ = ["AsyncNexaVoxa", "NexaVoxa"]

_C = TypeVar("_C", bound="NexaVoxa")
_A = TypeVar("_A", bound="AsyncNexaVoxa")


class NexaVoxa(SyncAPIClient):
    """The NexaVoxa API client.

    Args:
        api_key: An API key from Dashboard > Developers. Defaults to the
            ``NEXAVOXA_API_KEY`` environment variable. An ``nxa_test_`` key is a sandbox:
            calls are simulated, nobody is telephoned and nothing is charged.
        base_url: Defaults to ``NEXAVOXA_BASE_URL``, then ``https://api.nexavoxa.com``.
            Must be ``https://``; ``http://`` is accepted only for localhost, 127.0.0.1
            and [::1].
        timeout: Seconds to wait for each attempt (default 60), an ``httpx.Timeout``, or
            ``None`` for no timeout.
        max_retries: How many times a failed request may be sent again (default 2). Reads
            and deletes are retried after a connection error, a timeout, or a 408, 429 or
            5xx. Writes are retried only when the API refused them before acting (429, 503,
            409 ``idempotency_in_progress``) or never received them, or after a timeout
            when their Idempotency-Key lets the API answer the repeat from its record. A
            5xx on a write is raised, not retried, and so is a 409
            ``idempotency_result_unknown``. An event stream (``calls.events``) reconnects up
            to this many times in a row without a new event.
        default_headers: Headers to send with every request.
        http_client: Your own ``httpx.Client`` (proxies, transports). Closing this client
            does not close one you passed in.

    Use it as a context manager, or call :meth:`close`, to close its connections.
    """

    agents: AgentsResource
    calls: CallsResource
    campaigns: CampaignsResource
    phone_numbers: PhoneNumbersResource
    sip_trunks: SipTrunksResource
    contacts: ContactsResource
    conversations: ConversationsResource
    messages: MessagesResource
    knowledge_bases: KnowledgeBasesResource
    webhooks: WebhooksResource
    billing: BillingResource

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float | httpx.Timeout | None = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        default_headers: Mapping[str, str] | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http = http_client is None
        self._http = http_client or httpx.Client(timeout=self.timeout, follow_redirects=False)

        self.agents = AgentsResource(self)
        self.calls = CallsResource(self)
        self.campaigns = CampaignsResource(self)
        self.phone_numbers = PhoneNumbersResource(self)
        self.sip_trunks = SipTrunksResource(self)
        self.contacts = ContactsResource(self)
        self.conversations = ConversationsResource(self)
        self.messages = MessagesResource(self)
        self.knowledge_bases = KnowledgeBasesResource(self)
        self.webhooks = WebhooksResource(self)
        self.billing = BillingResource(self)

    def close(self) -> None:
        """Close the connections (not those of an ``http_client`` you passed in)."""
        if self._owns_http:
            self._http.close()

    def __enter__(self: _C) -> _C:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


class AsyncNexaVoxa(AsyncAPIClient):
    """The NexaVoxa API client for asyncio. The same methods as :class:`NexaVoxa`, awaited.

    List methods are not awaited to iterate: ``async for call in client.calls.list()``
    walks every page; ``page = await client.calls.list()`` gets the first. Neither is
    ``calls.events``: ``async for event in client.calls.events(call_id)``.

    Use it as an async context manager, or ``await client.close()``.
    """

    agents: AsyncAgentsResource
    calls: AsyncCallsResource
    campaigns: AsyncCampaignsResource
    phone_numbers: AsyncPhoneNumbersResource
    sip_trunks: AsyncSipTrunksResource
    contacts: AsyncContactsResource
    conversations: AsyncConversationsResource
    messages: AsyncMessagesResource
    knowledge_bases: AsyncKnowledgeBasesResource
    webhooks: AsyncWebhooksResource
    billing: AsyncBillingResource

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float | httpx.Timeout | None = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        default_headers: Mapping[str, str] | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http = http_client is None
        self._http = http_client or httpx.AsyncClient(timeout=self.timeout, follow_redirects=False)

        self.agents = AsyncAgentsResource(self)
        self.calls = AsyncCallsResource(self)
        self.campaigns = AsyncCampaignsResource(self)
        self.phone_numbers = AsyncPhoneNumbersResource(self)
        self.sip_trunks = AsyncSipTrunksResource(self)
        self.contacts = AsyncContactsResource(self)
        self.conversations = AsyncConversationsResource(self)
        self.messages = AsyncMessagesResource(self)
        self.knowledge_bases = AsyncKnowledgeBasesResource(self)
        self.webhooks = AsyncWebhooksResource(self)
        self.billing = AsyncBillingResource(self)

    async def close(self) -> None:
        """Close the connections (not those of an ``http_client`` you passed in)."""
        if self._owns_http:
            await self._http.aclose()

    async def __aenter__(self: _A) -> _A:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()
