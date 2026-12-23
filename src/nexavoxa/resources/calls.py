from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Any

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import Call, CallAction, CallErasure, CallEvent, CallRecording, WebCall
from ..pagination import AsyncPaginator, SyncPage
from ..streaming import AsyncStream, SyncStream

if TYPE_CHECKING:
    from ..params import CallOverridesParam

__all__ = ["AsyncCallsResource", "CallsResource"]


class CallsResource(SyncAPIResource):
    """Phone calls and browser calls: place them, follow and steer them live, read them,
    erase what was said.

    The commands to a live call (:meth:`end`, :meth:`mute`, :meth:`unmute`, :meth:`say`,
    :meth:`transfer`) answer 409 ``call_not_live`` once the call has ended or before its agent
    is on the line. A 504 ``agent_timeout`` means the agent did not confirm within five seconds
    and may still do it: send the command again with the same ``idempotency_key`` (pass your
    own), and the agent does it once.
    """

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

    def events(
        self,
        call_id: str,
        *,
        last_event_id: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> SyncStream[CallEvent]:
        """Follow a call as it happens: status, transcript, agent state, tools, commands.

        Iterate the stream for each :class:`~nexavoxa.models.CallEvent`. It starts with
        everything since the call began, carries on live and ends after ``call.ended``; the
        transcript, cost and outcome are then on :meth:`get`. If the connection closes or
        drops first, the stream reconnects with ``Last-Event-ID`` (up to ``max_retries``
        times in a row without a new event). ``last_event_id``: carry on after this event
        (a stream's ``last_event_id``) instead of starting from the beginning.

        A call that is over, with nothing left to send, is a 409 ``call_not_live``. The
        timeout applies between events; the API sends a keep-alive every 15 seconds.
        """
        return self._stream(
            "calls.events",
            CallEvent,
            path_params={"call_id": call_id},
            last_event_id=last_event_id,
            request_options=request_options,
        )

    def end(
        self,
        call_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Hang up a live call at once, even mid-sentence. It also stops a call still ringing.

        To say goodbye first, use :meth:`say` with ``end_after=True``. Ending a call that is
        already hanging up succeeds.
        """
        return self._request(
            "calls.end",
            CallAction,
            path_params={"call_id": call_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def mute(
        self,
        call_id: str,
        *,
        target: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Mute the agent (``target="agent"``, the default) or the caller (``"caller"``).

        A muted agent keeps listening, so the transcript goes on, but says nothing until it
        is unmuted. A muted caller is not heard by the agent, and what they say meanwhile is
        not in the transcript. While either side is muted the call is not ended for silence;
        the agent's maximum call length still applies, and the call is still billed.
        """
        return self._request(
            "calls.mute",
            CallAction,
            path_params={"call_id": call_id},
            body={"target": target},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def unmute(
        self,
        call_id: str,
        *,
        target: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Undo :meth:`mute` for the same ``target`` (``agent``, the default, or ``caller``).

        The agent does not answer what was said in the meantime: it speaks again from the
        caller's next turn, or when you use :meth:`say`.
        """
        return self._request(
            "calls.unmute",
            CallAction,
            path_params={"call_id": call_id},
            body={"target": target},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def say(
        self,
        call_id: str,
        *,
        text: str,
        interrupt: bool | NotGiven = NOT_GIVEN,
        end_after: bool | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Have the agent say ``text`` (up to 1,000 characters) on a live call.

        It waits its turn unless ``interrupt=True``; ``end_after=True`` hangs up once it has
        been said. The conversation goes on from there, and the words stay in the transcript.
        It answers once the line is queued, not once it has been said. While the agent is
        muted it is a 409 ``agent_muted``.
        """
        return self._request(
            "calls.say",
            CallAction,
            path_params={"call_id": call_id},
            body={"text": text, "interrupt": interrupt, "end_after": end_after},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def transfer(
        self,
        call_id: str,
        *,
        to: str,
        message: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Pass the caller to ``to``: a number in E.164 or a SIP address (``sip:sales@...``).

        ``message`` is what the agent says first; without it the caller is passed on without
        a word. It answers once the transfer has started: how it went is a ``call.transfer``
        event on :meth:`events`, and after a transfer that failed the agent is still on the
        call. Phone calls only: a browser call is a 409 ``cannot_transfer``.
        """
        return self._request(
            "calls.transfer",
            CallAction,
            path_params={"call_id": call_id},
            body={"to": to, "message": message},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncCallsResource(AsyncAPIResource):
    """Phone calls and browser calls: place them, follow and steer them live, read them,
    erase what was said.

    The commands to a live call (:meth:`end`, :meth:`mute`, :meth:`unmute`, :meth:`say`,
    :meth:`transfer`) answer 409 ``call_not_live`` once the call has ended or before its agent
    is on the line. A 504 ``agent_timeout`` means the agent did not confirm within five seconds
    and may still do it: send the command again with the same ``idempotency_key`` (pass your
    own), and the agent does it once.
    """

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

    def events(
        self,
        call_id: str,
        *,
        last_event_id: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> AsyncStream[CallEvent]:
        """Follow a call as it happens: status, transcript, agent state, tools, commands.

        Iterate the stream for each :class:`~nexavoxa.models.CallEvent`. It starts with
        everything since the call began, carries on live and ends after ``call.ended``; the
        transcript, cost and outcome are then on :meth:`get`. If the connection closes or
        drops first, the stream reconnects with ``Last-Event-ID`` (up to ``max_retries``
        times in a row without a new event). ``last_event_id``: carry on after this event
        (a stream's ``last_event_id``) instead of starting from the beginning.

        A call that is over, with nothing left to send, is a 409 ``call_not_live``. The
        timeout applies between events; the API sends a keep-alive every 15 seconds.
        """
        return self._stream(
            "calls.events",
            CallEvent,
            path_params={"call_id": call_id},
            last_event_id=last_event_id,
            request_options=request_options,
        )

    async def end(
        self,
        call_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Hang up a live call at once, even mid-sentence. It also stops a call still ringing.

        To say goodbye first, use :meth:`say` with ``end_after=True``. Ending a call that is
        already hanging up succeeds.
        """
        return await self._request(
            "calls.end",
            CallAction,
            path_params={"call_id": call_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def mute(
        self,
        call_id: str,
        *,
        target: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Mute the agent (``target="agent"``, the default) or the caller (``"caller"``).

        A muted agent keeps listening, so the transcript goes on, but says nothing until it
        is unmuted. A muted caller is not heard by the agent, and what they say meanwhile is
        not in the transcript. While either side is muted the call is not ended for silence;
        the agent's maximum call length still applies, and the call is still billed.
        """
        return await self._request(
            "calls.mute",
            CallAction,
            path_params={"call_id": call_id},
            body={"target": target},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def unmute(
        self,
        call_id: str,
        *,
        target: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Undo :meth:`mute` for the same ``target`` (``agent``, the default, or ``caller``).

        The agent does not answer what was said in the meantime: it speaks again from the
        caller's next turn, or when you use :meth:`say`.
        """
        return await self._request(
            "calls.unmute",
            CallAction,
            path_params={"call_id": call_id},
            body={"target": target},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def say(
        self,
        call_id: str,
        *,
        text: str,
        interrupt: bool | NotGiven = NOT_GIVEN,
        end_after: bool | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Have the agent say ``text`` (up to 1,000 characters) on a live call.

        It waits its turn unless ``interrupt=True``; ``end_after=True`` hangs up once it has
        been said. The conversation goes on from there, and the words stay in the transcript.
        It answers once the line is queued, not once it has been said. While the agent is
        muted it is a 409 ``agent_muted``.
        """
        return await self._request(
            "calls.say",
            CallAction,
            path_params={"call_id": call_id},
            body={"text": text, "interrupt": interrupt, "end_after": end_after},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def transfer(
        self,
        call_id: str,
        *,
        to: str,
        message: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> CallAction:
        """Pass the caller to ``to``: a number in E.164 or a SIP address (``sip:sales@...``).

        ``message`` is what the agent says first; without it the caller is passed on without
        a word. It answers once the transfer has started: how it went is a ``call.transfer``
        event on :meth:`events`, and after a transfer that failed the agent is still on the
        call. Phone calls only: a browser call is a 409 ``cannot_transfer``.
        """
        return await self._request(
            "calls.transfer",
            CallAction,
            path_params={"call_id": call_id},
            body={"to": to, "message": message},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )
