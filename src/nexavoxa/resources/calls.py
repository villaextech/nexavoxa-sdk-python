from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Any

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import Call, CallErasure, CallRecording, WebCall
from ..pagination import AsyncPaginator, SyncPage

if TYPE_CHECKING:
    from ..params import CallOverridesParam

__all__ = ["AsyncCallsResource", "CallsResource"]


class CallsResource(SyncAPIResource):
    """Phone calls and browser calls: place them, read them, erase what was said."""

    def create(
        self,
        *,
        agent_id: int,
        to: str,
        from_trunk_id: str | NotGiven | None = NOT_GIVEN,
        contact_name: str | NotGiven | None = NOT_GIVEN,
        contact_email: str | NotGiven | None = NOT_GIVEN,
        variables: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        overrides: CallOverridesParam | NotGiven | None = NOT_GIVEN,
        metadata: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Call:
        """Place an outbound call: ``agent_id`` telephones ``to`` (E.164, e.g. +14155550100).

        With a live key this rings a real phone and is charged. With a sandbox key
        (``nxa_test_``) nothing is dialled or charged and the call gets a canned transcript.
        An ``Idempotency-Key`` is always sent; pass your own to repeat the request safely
        from another process. The client sends it again only when the API refused it or
        never received it, or after a timeout, when the API answers the repeat from its
        record under the key. A 5xx is raised, not retried: the call may have been placed,
        so look it up (``calls.list(to=...)``) before you place it again.
        """
        return self._request(
            "calls.create",
            Call,
            body={
                "agent_id": agent_id,
                "to": to,
                "from_trunk_id": from_trunk_id,
                "contact_name": contact_name,
                "contact_email": contact_email,
                "variables": variables,
                "overrides": overrides,
                "metadata": metadata,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        agent_id: int | NotGiven = NOT_GIVEN,
        direction: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        outcome: str | NotGiven = NOT_GIVEN,
        created_after: str | datetime | NotGiven = NOT_GIVEN,
        created_before: str | datetime | NotGiven = NOT_GIVEN,
        to: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[Call]:
        """List your calls, newest first. Filters combine and apply to every page.

        ``direction``: ``outbound``, ``inbound`` or ``web``. ``status``: ``queued``,
        ``in_progress``, ``completed`` or ``failed``. ``outcome``: ``booked``, ``follow_up``,
        ``answered``, ``transferred``, ``not_relevant`` or ``no_engagement``.
        ``created_after``/``created_before``: ISO 8601 (no offset means UTC) or a datetime.
        ``to``: the other party's number, E.164.
        """
        return self._page(
            "calls.list",
            Call,
            query={
                "limit": limit,
                "starting_after": starting_after,
                "agent_id": agent_id,
                "direction": direction,
                "status": status,
                "outcome": outcome,
                "created_after": created_after,
                "created_before": created_before,
                "to": to,
            },
            request_options=request_options,
        )

    def get(self, call_id: str, *, request_options: RequestOptions | None = None) -> Call:
        """Get a call: status, cost, transcript, summary and captured data."""
        return self._request(
            "calls.get", Call, path_params={"call_id": call_id}, request_options=request_options
        )

    def erase(self, call_id: str, *, request_options: RequestOptions | None = None) -> CallErasure:
        """Erase a call's recording, transcript and summary (``DELETE /v1/calls/{id}``).

        This does not hang up a call in progress. The call record and what it cost are
        kept; what was said is gone for good.
        """
        return self._request(
            "calls.erase",
            CallErasure,
            path_params={"call_id": call_id},
            request_options=request_options,
        )

    def recording(
        self, call_id: str, *, request_options: RequestOptions | None = None
    ) -> CallRecording:
        """Get a short-lived link to a call's recording (fetch it before ``expires_at``)."""
        return self._request(
            "calls.recording",
            CallRecording,
            path_params={"call_id": call_id},
            request_options=request_options,
        )

    def set_outcome(
        self,
        call_id: str,
        *,
        outcome: str,
        detail: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Call:
        """Set what a call achieved; it wins over the agent's own classification.

        ``outcome``: ``booked``, ``follow_up``, ``answered``, ``transferred``,
        ``not_relevant`` or ``no_engagement``. ``detail``: one short line.
        """
        return self._request(
            "calls.set_outcome",
            Call,
            path_params={"call_id": call_id},
            body={"outcome": outcome, "detail": detail},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def create_web(
        self,
        *,
        agent_id: int,
        contact_name: str | NotGiven | None = NOT_GIVEN,
        variables: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        overrides: CallOverridesParam | NotGiven | None = NOT_GIVEN,
        metadata: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCall:
        """Start a browser call from your server and get its join token.

        Hand ``url`` and ``token`` to your web page, which joins the call with a LiveKit
        client. The token expires at ``expires_at``.
        """
        return self._request(
            "calls.create_web",
            WebCall,
            body={
                "agent_id": agent_id,
                "contact_name": contact_name,
                "variables": variables,
                "overrides": overrides,
                "metadata": metadata,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def create_browser(
        self,
        *,
        public_key: str,
        turnstile_token: str | NotGiven | None = NOT_GIVEN,
        metadata: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        origin: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCall:
        """Start a browser call with a publishable key (``pk_...``), as a web page does.

        This route is meant for browsers: a web page calls it directly with the agent's
        publishable key, and the API checks the page's ``Origin`` against the key's
        ``allowed_origins``. It does not send your API key. From a server, use
        :meth:`create_web` instead; this method exists for testing a key's settings, and
        ``origin`` sets the ``Origin`` header (it must be one the key allows).

        It is never retried after the request may have reached the API, because the API
        can't de-duplicate it (it takes no ``Idempotency-Key``).
        """
        return self._request(
            "calls.create_browser",
            WebCall,
            body={
                "public_key": public_key,
                "turnstile_token": turnstile_token,
                "metadata": metadata,
            },
            headers={"Origin": origin} if origin else None,
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncCallsResource(AsyncAPIResource):
    """Phone calls and browser calls: place them, read them, erase what was said."""

    async def create(
        self,
        *,
        agent_id: int,
        to: str,
        from_trunk_id: str | NotGiven | None = NOT_GIVEN,
        contact_name: str | NotGiven | None = NOT_GIVEN,
        contact_email: str | NotGiven | None = NOT_GIVEN,
        variables: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        overrides: CallOverridesParam | NotGiven | None = NOT_GIVEN,
        metadata: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Call:
        """Place an outbound call: ``agent_id`` telephones ``to`` (E.164, e.g. +14155550100).

        With a live key this rings a real phone and is charged. With a sandbox key
        (``nxa_test_``) nothing is dialled or charged and the call gets a canned transcript.
        An ``Idempotency-Key`` is always sent; pass your own to repeat the request safely
        from another process. The client sends it again only when the API refused it or
        never received it, or after a timeout, when the API answers the repeat from its
        record under the key. A 5xx is raised, not retried: the call may have been placed,
        so look it up (``calls.list(to=...)``) before you place it again.
        """
        return await self._request(
            "calls.create",
            Call,
            body={
                "agent_id": agent_id,
                "to": to,
                "from_trunk_id": from_trunk_id,
                "contact_name": contact_name,
                "contact_email": contact_email,
                "variables": variables,
                "overrides": overrides,
                "metadata": metadata,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        agent_id: int | NotGiven = NOT_GIVEN,
        direction: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        outcome: str | NotGiven = NOT_GIVEN,
        created_after: str | datetime | NotGiven = NOT_GIVEN,
        created_before: str | datetime | NotGiven = NOT_GIVEN,
        to: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[Call]:
        """List your calls, newest first. Filters combine and apply to every page.

        ``direction``: ``outbound``, ``inbound`` or ``web``. ``status``: ``queued``,
        ``in_progress``, ``completed`` or ``failed``. ``outcome``: ``booked``, ``follow_up``,
        ``answered``, ``transferred``, ``not_relevant`` or ``no_engagement``.
        ``created_after``/``created_before``: ISO 8601 (no offset means UTC) or a datetime.
        ``to``: the other party's number, E.164.
        """
        return self._page(
            "calls.list",
            Call,
            query={
                "limit": limit,
                "starting_after": starting_after,
                "agent_id": agent_id,
                "direction": direction,
                "status": status,
                "outcome": outcome,
                "created_after": created_after,
                "created_before": created_before,
                "to": to,
            },
            request_options=request_options,
        )

    async def get(self, call_id: str, *, request_options: RequestOptions | None = None) -> Call:
        """Get a call: status, cost, transcript, summary and captured data."""
        return await self._request(
            "calls.get", Call, path_params={"call_id": call_id}, request_options=request_options
        )

    async def erase(
        self, call_id: str, *, request_options: RequestOptions | None = None
    ) -> CallErasure:
        """Erase a call's recording, transcript and summary (``DELETE /v1/calls/{id}``).

        This does not hang up a call in progress. The call record and what it cost are
        kept; what was said is gone for good.
        """
        return await self._request(
            "calls.erase",
            CallErasure,
            path_params={"call_id": call_id},
            request_options=request_options,
        )

    async def recording(
        self, call_id: str, *, request_options: RequestOptions | None = None
    ) -> CallRecording:
        """Get a short-lived link to a call's recording (fetch it before ``expires_at``)."""
        return await self._request(
            "calls.recording",
            CallRecording,
            path_params={"call_id": call_id},
            request_options=request_options,
        )

    async def set_outcome(
        self,
        call_id: str,
        *,
        outcome: str,
        detail: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Call:
        """Set what a call achieved; it wins over the agent's own classification.

        ``outcome``: ``booked``, ``follow_up``, ``answered``, ``transferred``,
        ``not_relevant`` or ``no_engagement``. ``detail``: one short line.
        """
        return await self._request(
            "calls.set_outcome",
            Call,
            path_params={"call_id": call_id},
            body={"outcome": outcome, "detail": detail},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def create_web(
        self,
        *,
        agent_id: int,
        contact_name: str | NotGiven | None = NOT_GIVEN,
        variables: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        overrides: CallOverridesParam | NotGiven | None = NOT_GIVEN,
        metadata: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCall:
        """Start a browser call from your server and get its join token.

        Hand ``url`` and ``token`` to your web page, which joins the call with a LiveKit
        client. The token expires at ``expires_at``.
        """
        return await self._request(
            "calls.create_web",
            WebCall,
            body={
                "agent_id": agent_id,
                "contact_name": contact_name,
                "variables": variables,
                "overrides": overrides,
                "metadata": metadata,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def create_browser(
        self,
        *,
        public_key: str,
        turnstile_token: str | NotGiven | None = NOT_GIVEN,
        metadata: Mapping[str, Any] | NotGiven | None = NOT_GIVEN,
        origin: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebCall:
        """Start a browser call with a publishable key (``pk_...``), as a web page does.

        This route is meant for browsers: a web page calls it directly with the agent's
        publishable key, and the API checks the page's ``Origin`` against the key's
        ``allowed_origins``. It does not send your API key. From a server, use
        :meth:`create_web` instead; this method exists for testing a key's settings, and
        ``origin`` sets the ``Origin`` header (it must be one the key allows).

        It is never retried after the request may have reached the API, because the API
        can't de-duplicate it (it takes no ``Idempotency-Key``).
        """
        return await self._request(
            "calls.create_browser",
            WebCall,
            body={
                "public_key": public_key,
                "turnstile_token": turnstile_token,
                "metadata": metadata,
            },
            headers={"Origin": origin} if origin else None,
            request_options=request_options,
        )
