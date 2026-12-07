from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import Agent, AgentOptions, AgentTemplateList, WebCallKey, WebCallKeyList
from ..pagination import AsyncPaginator, SyncPage

if TYPE_CHECKING:
    from .._client import AsyncNexaVoxa, NexaVoxa
    from ..params import (
        AgentAnalysisParam,
        AgentCaptureFieldParam,
        AgentConversationParam,
        AgentGreetingParam,
        AgentLlmParam,
        AgentPrivacyParam,
        AgentSttParam,
        AgentTtsParam,
        AgentVoicemailParam,
    )

__all__ = ["AgentsResource", "AsyncAgentsResource", "AsyncWebKeysResource", "WebKeysResource"]


class WebKeysResource(SyncAPIResource):
    """Publishable keys (``pk_...``) that let a web page start browser calls to one agent."""

    def create(
        self,
        agent_id: int,
        *,
        allowed_origins: Sequence[str],
        name: str | NotGiven = NOT_GIVEN,
        enabled: bool | NotGiven = NOT_GIVEN,
        daily_call_limit: int | NotGiven = NOT_GIVEN,
        max_concurrent: int | NotGiven = NOT_GIVEN,
        captcha_enabled: bool | NotGiven = NOT_GIVEN,
        turnstile_site_key: str | NotGiven | None = NOT_GIVEN,
        turnstile_secret: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCallKey:
        """Make a publishable key for browser calls to this agent.

        ``allowed_origins`` lists the websites that may use it, e.g.
        ``["https://www.example.com"]`` (https, or http for localhost).
        """
        return self._request(
            "agents.web_keys.create",
            WebCallKey,
            path_params={"agent_id": agent_id},
            body={
                "allowed_origins": allowed_origins,
                "name": name,
                "enabled": enabled,
                "daily_call_limit": daily_call_limit,
                "max_concurrent": max_concurrent,
                "captcha_enabled": captcha_enabled,
                "turnstile_site_key": turnstile_site_key,
                "turnstile_secret": turnstile_secret,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(
        self, agent_id: int, *, request_options: RequestOptions | None = None
    ) -> WebCallKeyList:
        """This agent's publishable keys."""
        return self._request(
            "agents.web_keys.list",
            WebCallKeyList,
            path_params={"agent_id": agent_id},
            request_options=request_options,
        )

    def update(
        self,
        agent_id: int,
        key_id: int,
        *,
        name: str | NotGiven = NOT_GIVEN,
        allowed_origins: Sequence[str] | NotGiven = NOT_GIVEN,
        enabled: bool | NotGiven = NOT_GIVEN,
        daily_call_limit: int | NotGiven = NOT_GIVEN,
        max_concurrent: int | NotGiven = NOT_GIVEN,
        captcha_enabled: bool | NotGiven = NOT_GIVEN,
        turnstile_site_key: str | NotGiven | None = NOT_GIVEN,
        turnstile_secret: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCallKey:
        """Change a publishable key. Only the fields you pass change.

        ``enabled=False`` switches the key off. ``turnstile_site_key=None`` or
        ``turnstile_secret=None`` clears it.
        """
        return self._request(
            "agents.web_keys.update",
            WebCallKey,
            path_params={"agent_id": agent_id, "key_id": key_id},
            body={
                "name": name,
                "allowed_origins": allowed_origins,
                "enabled": enabled,
                "daily_call_limit": daily_call_limit,
                "max_concurrent": max_concurrent,
                "captcha_enabled": captcha_enabled,
                "turnstile_site_key": turnstile_site_key,
                "turnstile_secret": turnstile_secret,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def delete(
        self, agent_id: int, key_id: int, *, request_options: RequestOptions | None = None
    ) -> None:
        """Remove a publishable key. Pages using it can no longer start calls."""
        self._request_empty(
            "agents.web_keys.delete",
            path_params={"agent_id": agent_id, "key_id": key_id},
            request_options=request_options,
        )


class AgentsResource(SyncAPIResource):
    """Voice agents: create from a template or a description, configure, delete."""

    web_keys: WebKeysResource

    def __init__(self, client: NexaVoxa) -> None:
        super().__init__(client)
        self.web_keys = WebKeysResource(client)

    def create(
        self,
        *,
        template_id: int | NotGiven | None = NOT_GIVEN,
        description: str | NotGiven | None = NOT_GIVEN,
        name: str | NotGiven | None = NOT_GIVEN,
        instructions: str | NotGiven | None = NOT_GIVEN,
        welcome_message: str | NotGiven | None = NOT_GIVEN,
        language: str | NotGiven | None = NOT_GIVEN,
        voice: str | NotGiven | None = NOT_GIVEN,
        knowledge_base_id: str | NotGiven | None = NOT_GIVEN,
        max_duration_secs: int | NotGiven | None = NOT_GIVEN,
        greeting: AgentGreetingParam | NotGiven = NOT_GIVEN,
        llm: AgentLlmParam | NotGiven = NOT_GIVEN,
        stt: AgentSttParam | NotGiven = NOT_GIVEN,
        tts: AgentTtsParam | NotGiven = NOT_GIVEN,
        realtime_options: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        conversation: AgentConversationParam | NotGiven = NOT_GIVEN,
        voicemail: AgentVoicemailParam | NotGiven = NOT_GIVEN,
        privacy: AgentPrivacyParam | NotGiven = NOT_GIVEN,
        analysis: AgentAnalysisParam | NotGiven = NOT_GIVEN,
        tools: Sequence[Mapping[str, Any]] | NotGiven = NOT_GIVEN,
        capture_fields: Sequence[AgentCaptureFieldParam] | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Agent:
        """Create an agent.

        Start from ``template_id`` (see :meth:`templates`) or a one-sentence
        ``description`` we draft the agent from, then set anything else on top.
        """
        return self._request(
            "agents.create",
            Agent,
            body={
                "template_id": template_id,
                "description": description,
                "name": name,
                "instructions": instructions,
                "welcome_message": welcome_message,
                "language": language,
                "voice": voice,
                "knowledge_base_id": knowledge_base_id,
                "max_duration_secs": max_duration_secs,
                "greeting": greeting,
                "llm": llm,
                "stt": stt,
                "tts": tts,
                "realtime_options": realtime_options,
                "conversation": conversation,
                "voicemail": voicemail,
                "privacy": privacy,
                "analysis": analysis,
                "tools": tools,
                "capture_fields": capture_fields,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: int | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[Agent]:
        """List your agents, newest first. Iterate the page for every agent."""
        return self._page(
            "agents.list",
            Agent,
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    def templates(self, *, request_options: RequestOptions | None = None) -> AgentTemplateList:
        """Templates you can copy with ``create(template_id=...)``."""
        return self._request("agents.templates", AgentTemplateList, request_options=request_options)

    def options(self, *, request_options: RequestOptions | None = None) -> AgentOptions:
        """Providers, models, voices, languages and realtime options to choose from."""
        return self._request("agents.options", AgentOptions, request_options=request_options)

    def get(self, agent_id: int, *, request_options: RequestOptions | None = None) -> Agent:
        """Get an agent."""
        return self._request(
            "agents.get",
            Agent,
            path_params={"agent_id": agent_id},
            request_options=request_options,
        )

    def update(
        self,
        agent_id: int,
        *,
        name: str | NotGiven | None = NOT_GIVEN,
        instructions: str | NotGiven | None = NOT_GIVEN,
        welcome_message: str | NotGiven | None = NOT_GIVEN,
        language: str | NotGiven | None = NOT_GIVEN,
        voice: str | NotGiven | None = NOT_GIVEN,
        knowledge_base_id: str | NotGiven | None = NOT_GIVEN,
        max_duration_secs: int | NotGiven | None = NOT_GIVEN,
        greeting: AgentGreetingParam | NotGiven = NOT_GIVEN,
        llm: AgentLlmParam | NotGiven = NOT_GIVEN,
        stt: AgentSttParam | NotGiven = NOT_GIVEN,
        tts: AgentTtsParam | NotGiven = NOT_GIVEN,
        realtime_options: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        conversation: AgentConversationParam | NotGiven = NOT_GIVEN,
        voicemail: AgentVoicemailParam | NotGiven = NOT_GIVEN,
        privacy: AgentPrivacyParam | NotGiven = NOT_GIVEN,
        analysis: AgentAnalysisParam | NotGiven = NOT_GIVEN,
        tools: Sequence[Mapping[str, Any]] | NotGiven = NOT_GIVEN,
        capture_fields: Sequence[AgentCaptureFieldParam] | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Agent:
        """Update an agent. Only the fields you pass change.

        ``None`` is a value here: ``welcome_message=None`` turns the greeting off and
        ``knowledge_base_id=None`` detaches the knowledge base. Groups (``llm``, ``tts``,
        ...) merge per key; ``tools`` and ``capture_fields`` replace the whole list.
        """
        return self._request(
            "agents.update",
            Agent,
            path_params={"agent_id": agent_id},
            body={
                "name": name,
                "instructions": instructions,
                "welcome_message": welcome_message,
                "language": language,
                "voice": voice,
                "knowledge_base_id": knowledge_base_id,
                "max_duration_secs": max_duration_secs,
                "greeting": greeting,
                "llm": llm,
                "stt": stt,
                "tts": tts,
                "realtime_options": realtime_options,
                "conversation": conversation,
                "voicemail": voicemail,
                "privacy": privacy,
                "analysis": analysis,
                "tools": tools,
                "capture_fields": capture_fields,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def delete(self, agent_id: int, *, request_options: RequestOptions | None = None) -> None:
        """Delete an agent."""
        self._request_empty(
            "agents.delete",
            path_params={"agent_id": agent_id},
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncWebKeysResource(AsyncAPIResource):
    """Publishable keys (``pk_...``) that let a web page start browser calls to one agent."""

    async def create(
        self,
        agent_id: int,
        *,
        allowed_origins: Sequence[str],
        name: str | NotGiven = NOT_GIVEN,
        enabled: bool | NotGiven = NOT_GIVEN,
        daily_call_limit: int | NotGiven = NOT_GIVEN,
        max_concurrent: int | NotGiven = NOT_GIVEN,
        captcha_enabled: bool | NotGiven = NOT_GIVEN,
        turnstile_site_key: str | NotGiven | None = NOT_GIVEN,
        turnstile_secret: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCallKey:
        """Make a publishable key for browser calls to this agent.

        ``allowed_origins`` lists the websites that may use it, e.g.
        ``["https://www.example.com"]`` (https, or http for localhost).
        """
        return await self._request(
            "agents.web_keys.create",
            WebCallKey,
            path_params={"agent_id": agent_id},
            body={
                "allowed_origins": allowed_origins,
                "name": name,
                "enabled": enabled,
                "daily_call_limit": daily_call_limit,
                "max_concurrent": max_concurrent,
                "captcha_enabled": captcha_enabled,
                "turnstile_site_key": turnstile_site_key,
                "turnstile_secret": turnstile_secret,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def list(
        self, agent_id: int, *, request_options: RequestOptions | None = None
    ) -> WebCallKeyList:
        """This agent's publishable keys."""
        return await self._request(
            "agents.web_keys.list",
            WebCallKeyList,
            path_params={"agent_id": agent_id},
            request_options=request_options,
        )

    async def update(
        self,
        agent_id: int,
        key_id: int,
        *,
        name: str | NotGiven = NOT_GIVEN,
        allowed_origins: Sequence[str] | NotGiven = NOT_GIVEN,
        enabled: bool | NotGiven = NOT_GIVEN,
        daily_call_limit: int | NotGiven = NOT_GIVEN,
        max_concurrent: int | NotGiven = NOT_GIVEN,
        captcha_enabled: bool | NotGiven = NOT_GIVEN,
        turnstile_site_key: str | NotGiven | None = NOT_GIVEN,
        turnstile_secret: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCallKey:
        """Change a publishable key. Only the fields you pass change.

        ``enabled=False`` switches the key off. ``turnstile_site_key=None`` or
        ``turnstile_secret=None`` clears it.
        """
        return await self._request(
            "agents.web_keys.update",
            WebCallKey,
            path_params={"agent_id": agent_id, "key_id": key_id},
            body={
                "name": name,
                "allowed_origins": allowed_origins,
                "enabled": enabled,
                "daily_call_limit": daily_call_limit,
                "max_concurrent": max_concurrent,
                "captcha_enabled": captcha_enabled,
                "turnstile_site_key": turnstile_site_key,
                "turnstile_secret": turnstile_secret,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def delete(
        self, agent_id: int, key_id: int, *, request_options: RequestOptions | None = None
    ) -> None:
        """Remove a publishable key. Pages using it can no longer start calls."""
        await self._request_empty(
            "agents.web_keys.delete",
            path_params={"agent_id": agent_id, "key_id": key_id},
            request_options=request_options,
        )


class AsyncAgentsResource(AsyncAPIResource):
    """Voice agents: create from a template or a description, configure, delete."""

    web_keys: AsyncWebKeysResource

    def __init__(self, client: AsyncNexaVoxa) -> None:
        super().__init__(client)
        self.web_keys = AsyncWebKeysResource(client)

    async def create(
        self,
        *,
        template_id: int | NotGiven | None = NOT_GIVEN,
        description: str | NotGiven | None = NOT_GIVEN,
        name: str | NotGiven | None = NOT_GIVEN,
        instructions: str | NotGiven | None = NOT_GIVEN,
        welcome_message: str | NotGiven | None = NOT_GIVEN,
        language: str | NotGiven | None = NOT_GIVEN,
        voice: str | NotGiven | None = NOT_GIVEN,
        knowledge_base_id: str | NotGiven | None = NOT_GIVEN,
        max_duration_secs: int | NotGiven | None = NOT_GIVEN,
        greeting: AgentGreetingParam | NotGiven = NOT_GIVEN,
        llm: AgentLlmParam | NotGiven = NOT_GIVEN,
        stt: AgentSttParam | NotGiven = NOT_GIVEN,
        tts: AgentTtsParam | NotGiven = NOT_GIVEN,
        realtime_options: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        conversation: AgentConversationParam | NotGiven = NOT_GIVEN,
        voicemail: AgentVoicemailParam | NotGiven = NOT_GIVEN,
        privacy: AgentPrivacyParam | NotGiven = NOT_GIVEN,
        analysis: AgentAnalysisParam | NotGiven = NOT_GIVEN,
        tools: Sequence[Mapping[str, Any]] | NotGiven = NOT_GIVEN,
        capture_fields: Sequence[AgentCaptureFieldParam] | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Agent:
        """Create an agent.

        Start from ``template_id`` (see :meth:`templates`) or a one-sentence
        ``description`` we draft the agent from, then set anything else on top.
        """
        return await self._request(
            "agents.create",
            Agent,
            body={
                "template_id": template_id,
                "description": description,
                "name": name,
                "instructions": instructions,
                "welcome_message": welcome_message,
                "language": language,
                "voice": voice,
                "knowledge_base_id": knowledge_base_id,
                "max_duration_secs": max_duration_secs,
                "greeting": greeting,
                "llm": llm,
                "stt": stt,
                "tts": tts,
                "realtime_options": realtime_options,
                "conversation": conversation,
                "voicemail": voicemail,
                "privacy": privacy,
                "analysis": analysis,
                "tools": tools,
                "capture_fields": capture_fields,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: int | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[Agent]:
        """List your agents, newest first. Iterate the page for every agent."""
        return self._page(
            "agents.list",
            Agent,
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    async def templates(
        self, *, request_options: RequestOptions | None = None
    ) -> AgentTemplateList:
        """Templates you can copy with ``create(template_id=...)``."""
        return await self._request(
            "agents.templates", AgentTemplateList, request_options=request_options
        )

    async def options(self, *, request_options: RequestOptions | None = None) -> AgentOptions:
        """Providers, models, voices, languages and realtime options to choose from."""
        return await self._request("agents.options", AgentOptions, request_options=request_options)

    async def get(self, agent_id: int, *, request_options: RequestOptions | None = None) -> Agent:
        """Get an agent."""
        return await self._request(
            "agents.get",
            Agent,
            path_params={"agent_id": agent_id},
            request_options=request_options,
        )

    async def update(
        self,
        agent_id: int,
        *,
        name: str | NotGiven | None = NOT_GIVEN,
        instructions: str | NotGiven | None = NOT_GIVEN,
        welcome_message: str | NotGiven | None = NOT_GIVEN,
        language: str | NotGiven | None = NOT_GIVEN,
        voice: str | NotGiven | None = NOT_GIVEN,
        knowledge_base_id: str | NotGiven | None = NOT_GIVEN,
        max_duration_secs: int | NotGiven | None = NOT_GIVEN,
        greeting: AgentGreetingParam | NotGiven = NOT_GIVEN,
        llm: AgentLlmParam | NotGiven = NOT_GIVEN,
        stt: AgentSttParam | NotGiven = NOT_GIVEN,
        tts: AgentTtsParam | NotGiven = NOT_GIVEN,
        realtime_options: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        conversation: AgentConversationParam | NotGiven = NOT_GIVEN,
        voicemail: AgentVoicemailParam | NotGiven = NOT_GIVEN,
        privacy: AgentPrivacyParam | NotGiven = NOT_GIVEN,
        analysis: AgentAnalysisParam | NotGiven = NOT_GIVEN,
        tools: Sequence[Mapping[str, Any]] | NotGiven = NOT_GIVEN,
        capture_fields: Sequence[AgentCaptureFieldParam] | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Agent:
        """Update an agent. Only the fields you pass change.

        ``None`` is a value here: ``welcome_message=None`` turns the greeting off and
        ``knowledge_base_id=None`` detaches the knowledge base. Groups (``llm``, ``tts``,
        ...) merge per key; ``tools`` and ``capture_fields`` replace the whole list.
        """
        return await self._request(
            "agents.update",
            Agent,
            path_params={"agent_id": agent_id},
            body={
                "name": name,
                "instructions": instructions,
                "welcome_message": welcome_message,
                "language": language,
                "voice": voice,
                "knowledge_base_id": knowledge_base_id,
                "max_duration_secs": max_duration_secs,
                "greeting": greeting,
                "llm": llm,
                "stt": stt,
                "tts": tts,
                "realtime_options": realtime_options,
                "conversation": conversation,
                "voicemail": voicemail,
                "privacy": privacy,
                "analysis": analysis,
                "tools": tools,
                "capture_fields": capture_fields,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def delete(self, agent_id: int, *, request_options: RequestOptions | None = None) -> None:
        """Delete an agent."""
        await self._request_empty(
            "agents.delete",
            path_params={"agent_id": agent_id},
            request_options=request_options,
        )
