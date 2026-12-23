from __future__ import annotations

from datetime import datetime

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import Message, OptOutStatus
from ..pagination import AsyncPaginator, SyncPage

__all__ = ["AsyncMessagesResource", "MessagesResource"]


def _message_id(message_id: object) -> int | str:
    """A message's id, which is a number.

    Anything else is refused before a URL is built: ``get("opt-out-status")`` would
    otherwise be ``GET /v1/messages/opt-out-status``, another operation.
    """
    if isinstance(message_id, int) and not isinstance(message_id, bool):
        return message_id
    if isinstance(message_id, str) and message_id.isascii() and message_id.isdigit():
        return message_id
    msg = f"message_id must be a message's id, a whole number (got {message_id!r})."
    raise ValueError(msg)


class MessagesResource(SyncAPIResource):
    """Text messages (SMS), sent from the Twilio number you connected.

    You see your organisation's texts; on a personal account, your own. Website chat,
    Facebook and Instagram messages are in ``conversations``.
    """

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: int | NotGiven = NOT_GIVEN,
        number: str | NotGiven = NOT_GIVEN,
        direction: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        created_after: str | datetime | NotGiven = NOT_GIVEN,
        created_before: str | datetime | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[Message]:
        """List the texts to and from your contacts, newest first, whoever sent them: you, an
        agent, a campaign or an automatic reply. Filters combine and apply to every page.

        ``number``: only texts to or from this person, E.164. ``direction``: ``inbound`` or
        ``outbound``. ``status``: ``received``, ``queued``, ``sent``, ``delivered`` or
        ``failed``. ``created_after``/``created_before``: ISO 8601 (no offset means UTC) or a
        datetime. Texts you receive are listed once replies are on for the number
        (``phone_numbers.enable_replies``).
        """
        return self._page(
            "messages.list",
            Message,
            query={
                "limit": limit,
                "starting_after": starting_after,
                "number": number,
                "direction": direction,
                "status": status,
                "created_after": created_after,
                "created_before": created_before,
            },
            request_options=request_options,
        )

    def send(
        self,
        *,
        to: str,
        body: str,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Message:
        """Text ``to`` (E.164) from your connected Twilio number. Twilio charges you for it.

        ``body``: 1 to 1,600 characters; Twilio splits a long text into parts and charges
        each. Someone who replied STOP is not texted: that is a 409 ``recipient_opted_out``
        (see :meth:`opt_out_status`). A text Twilio refuses comes back with ``status``
        ``failed`` and the reason in ``error``. Otherwise ``status`` starts as ``queued``;
        follow it with :meth:`get`. A new number is added to your contacts.

        An ``Idempotency-Key`` is always sent, so a retry can't text the person twice. A 5xx
        or a 409 ``idempotency_result_unknown`` means the text may have gone: look for it
        (``list(number=to)``) before you send it again. A sandbox key gets a simulated
        message: nothing is sent or stored, and its ``id`` can't be read back.
        """
        return self._request(
            "messages.send",
            Message,
            body={"to": to, "body": body},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def get(self, message_id: int, *, request_options: RequestOptions | None = None) -> Message:
        """Get a text and its delivery status. ``error`` says why a text failed.

        ``message_id`` must be a number: anything else raises ``ValueError``.
        """
        return self._request(
            "messages.get",
            Message,
            path_params={"message_id": _message_id(message_id)},
            request_options=request_options,
        )

    def opt_out_status(
        self, number: str, *, request_options: RequestOptions | None = None
    ) -> OptOutStatus:
        """Whether ``number`` (E.164) replied STOP to you, so that :meth:`send` refuses it.

        Only they can undo it, by texting START. A STOP is known only when it reached us, so
        replies must be on for your number; Twilio blocks those numbers either way.
        """
        return self._request(
            "messages.opt_out_status",
            OptOutStatus,
            query={"number": number},
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncMessagesResource(AsyncAPIResource):
    """Text messages (SMS), sent from the Twilio number you connected.

    You see your organisation's texts; on a personal account, your own. Website chat,
    Facebook and Instagram messages are in ``conversations``.
    """

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: int | NotGiven = NOT_GIVEN,
        number: str | NotGiven = NOT_GIVEN,
        direction: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        created_after: str | datetime | NotGiven = NOT_GIVEN,
        created_before: str | datetime | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[Message]:
        """List the texts to and from your contacts, newest first, whoever sent them: you, an
        agent, a campaign or an automatic reply. Filters combine and apply to every page.

        ``number``: only texts to or from this person, E.164. ``direction``: ``inbound`` or
        ``outbound``. ``status``: ``received``, ``queued``, ``sent``, ``delivered`` or
        ``failed``. ``created_after``/``created_before``: ISO 8601 (no offset means UTC) or a
        datetime. Texts you receive are listed once replies are on for the number
        (``phone_numbers.enable_replies``).
        """
        return self._page(
            "messages.list",
            Message,
            query={
                "limit": limit,
                "starting_after": starting_after,
                "number": number,
                "direction": direction,
                "status": status,
                "created_after": created_after,
                "created_before": created_before,
            },
            request_options=request_options,
        )

    async def send(
        self,
        *,
        to: str,
        body: str,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Message:
        """Text ``to`` (E.164) from your connected Twilio number. Twilio charges you for it.

        ``body``: 1 to 1,600 characters; Twilio splits a long text into parts and charges
        each. Someone who replied STOP is not texted: that is a 409 ``recipient_opted_out``
        (see :meth:`opt_out_status`). A text Twilio refuses comes back with ``status``
        ``failed`` and the reason in ``error``. Otherwise ``status`` starts as ``queued``;
        follow it with :meth:`get`. A new number is added to your contacts.

        An ``Idempotency-Key`` is always sent, so a retry can't text the person twice. A 5xx
        or a 409 ``idempotency_result_unknown`` means the text may have gone: look for it
        (``list(number=to)``) before you send it again. A sandbox key gets a simulated
        message: nothing is sent or stored, and its ``id`` can't be read back.
        """
        return await self._request(
            "messages.send",
            Message,
            body={"to": to, "body": body},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def get(
        self, message_id: int, *, request_options: RequestOptions | None = None
    ) -> Message:
        """Get a text and its delivery status. ``error`` says why a text failed.

        ``message_id`` must be a number: anything else raises ``ValueError``.
        """
        return await self._request(
            "messages.get",
            Message,
            path_params={"message_id": _message_id(message_id)},
            request_options=request_options,
        )

    async def opt_out_status(
        self, number: str, *, request_options: RequestOptions | None = None
    ) -> OptOutStatus:
        """Whether ``number`` (E.164) replied STOP to you, so that :meth:`send` refuses it.

        Only they can undo it, by texting START. A STOP is known only when it reached us, so
        replies must be on for your number; Twilio blocks those numbers either way.
        """
        return await self._request(
            "messages.opt_out_status",
            OptOutStatus,
            query={"number": number},
            request_options=request_options,
        )
