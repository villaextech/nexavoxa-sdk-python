from __future__ import annotations

from collections.abc import Sequence

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import (
    AvailablePhoneNumberList,
    EnableRepliesResult,
    InboundConfigTestResult,
    PhoneNumber,
    PhoneNumberList,
    PurchasedPhoneNumber,
    ReplyStatus,
)

__all__ = ["AsyncPhoneNumbersResource", "PhoneNumbersResource"]


class PhoneNumbersResource(SyncAPIResource):
    """Inbound numbers: find and buy them, register your own, route each to an agent.

    A ``number_id`` is the number's trunk id (``ST_...``) or the number itself in E.164.
    """

    def list(self, *, request_options: RequestOptions | None = None) -> PhoneNumberList:
        """Your inbound phone numbers and the agent each routes to."""
        return self._request("phone_numbers.list", PhoneNumberList, request_options=request_options)

    def register(
        self,
        *,
        phone_number: str,
        name: str | NotGiven | None = NOT_GIVEN,
        agent_id: int | NotGiven | None = NOT_GIVEN,
        auth_username: str | NotGiven | None = NOT_GIVEN,
        auth_password: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Register a number you already have with a SIP provider (E.164).

        Point the provider at the returned ``sip_uri``. Pass ``agent_id`` to route it
        straight away. Works the same with a sandbox key: it is real.
        """
        return self._request(
            "phone_numbers.register",
            PhoneNumber,
            body={
                "phone_number": phone_number,
                "name": name,
                "agent_id": agent_id,
                "auth_username": auth_username,
                "auth_password": auth_password,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def search_available(
        self,
        *,
        country: str | NotGiven = NOT_GIVEN,
        area_code: str | NotGiven = NOT_GIVEN,
        contains: str | NotGiven = NOT_GIVEN,
        limit: int | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AvailablePhoneNumberList:
        """Numbers you can buy now on your connected Twilio account (``country`` e.g. US)."""
        return self._request(
            "phone_numbers.search_available",
            AvailablePhoneNumberList,
            query={
                "country": country,
                "area_code": area_code,
                "contains": contains,
                "limit": limit,
            },
            request_options=request_options,
        )

    def purchase(
        self,
        *,
        phone_number: str,
        label: str | NotGiven | None = NOT_GIVEN,
        agent_id: int | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PurchasedPhoneNumber:
        """Buy a number on your own Twilio account and wire it up (real with any key).

        Check ``wired`` and ``routing_error`` in the result: the number can be yours
        but not yet routed.
        """
        return self._request(
            "phone_numbers.purchase",
            PurchasedPhoneNumber,
            body={"phone_number": phone_number, "label": label, "agent_id": agent_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def assign(
        self,
        number_id: str,
        *,
        agent_id: int,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Route a number to an agent. ``number_id``: the trunk id or the number in E.164."""
        return self._request(
            "phone_numbers.assign",
            PhoneNumber,
            path_params={"number_id": number_id},
            body={"agent_id": agent_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def reply_status(
        self, numbers: Sequence[str] | str, *, request_options: RequestOptions | None = None
    ) -> ReplyStatus:
        """Whether texts to these numbers (E.164, at most 10) come back to your inbox."""
        joined = numbers if isinstance(numbers, str) else ",".join(numbers)
        return self._request(
            "phone_numbers.reply_status",
            ReplyStatus,
            query={"numbers": joined},
            request_options=request_options,
        )

    def enable_replies(
        self,
        number_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> EnableRepliesResult:
        """Send texts that arrive at a number (on your Twilio account) to your inbox."""
        return self._request(
            "phone_numbers.enable_replies",
            EnableRepliesResult,
            path_params={"number_id": number_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def get(self, number_id: str, *, request_options: RequestOptions | None = None) -> PhoneNumber:
        """One of your inbound numbers, with its inbound config webhook and its last failure."""
        return self._request(
            "phone_numbers.get",
            PhoneNumber,
            path_params={"number_id": number_id},
            request_options=request_options,
        )

    def update(
        self,
        number_id: str,
        *,
        name: str | NotGiven = NOT_GIVEN,
        inbound_config_url: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Rename a number, or set its inbound config webhook. Only the fields you pass change.

        ``name``: up to 64 characters, not blank. With ``inbound_config_url`` (a public
        ``https://`` address) each inbound call first asks your server which agent answers
        and with what variables; your server has 3 seconds, and if it fails the number's own
        agent answers as usual. The first time, the result carries ``inbound_config_secret``,
        shown only once. ``inbound_config_url=None`` turns the webhook off and forgets the
        secret. The number still has to be routed to an agent (:meth:`assign`).
        """
        return self._request(
            "phone_numbers.update",
            PhoneNumber,
            path_params={"number_id": number_id},
            body={"name": name, "inbound_config_url": inbound_config_url},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def delete(self, number_id: str, *, request_options: RequestOptions | None = None) -> None:
        """Remove a number from NexaVoxa: its route, its trunk and its settings.

        Calls to it are no longer answered. **It does not cancel the number with your
        carrier**: a number on your Twilio account, one bought with :meth:`purchase` included,
        stays yours and Twilio bills you for it until you release it there. To use it here
        again, :meth:`register` it. This is real with a sandbox key too.
        """
        self._request_empty(
            "phone_numbers.delete",
            path_params={"number_id": number_id},
            request_options=request_options,
        )

    def unassign(
        self,
        number_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Stop routing a number to its agent: inbound calls to it are no longer answered.

        The number stays yours, with its name and settings; :meth:`assign` routes it again.
        Fine on a number that is not routed.
        """
        return self._request(
            "phone_numbers.unassign",
            PhoneNumber,
            path_params={"number_id": number_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def rotate_inbound_config_secret(
        self,
        number_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Make a new inbound config signing secret, returned once in
        ``inbound_config_secret``. The old one stops working at once."""
        return self._request(
            "phone_numbers.rotate_inbound_config_secret",
            PhoneNumber,
            path_params={"number_id": number_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def test_inbound_config(
        self,
        number_id: str,
        *,
        from_: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> InboundConfigTestResult:
        """Send your inbound config webhook a signed sample call and see what would happen.

        ``from_`` (the API's ``from``) is the caller's number in the sample, in E.164: left
        out, an example number; ``None``, a caller who hides their number. No call is placed
        and nothing is charged, but the request to your server is real, with a sandbox key
        too.
        """
        return self._request(
            "phone_numbers.test_inbound_config",
            InboundConfigTestResult,
            path_params={"number_id": number_id},
            body={"from": from_},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncPhoneNumbersResource(AsyncAPIResource):
    """Inbound numbers: find and buy them, register your own, route each to an agent.

    A ``number_id`` is the number's trunk id (``ST_...``) or the number itself in E.164.
    """

    async def list(self, *, request_options: RequestOptions | None = None) -> PhoneNumberList:
        """Your inbound phone numbers and the agent each routes to."""
        return await self._request(
            "phone_numbers.list", PhoneNumberList, request_options=request_options
        )

    async def register(
        self,
        *,
        phone_number: str,
        name: str | NotGiven | None = NOT_GIVEN,
        agent_id: int | NotGiven | None = NOT_GIVEN,
        auth_username: str | NotGiven | None = NOT_GIVEN,
        auth_password: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Register a number you already have with a SIP provider (E.164).

        Point the provider at the returned ``sip_uri``. Pass ``agent_id`` to route it
        straight away. Works the same with a sandbox key: it is real.
        """
        return await self._request(
            "phone_numbers.register",
            PhoneNumber,
            body={
                "phone_number": phone_number,
                "name": name,
                "agent_id": agent_id,
                "auth_username": auth_username,
                "auth_password": auth_password,
            },
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def search_available(
        self,
        *,
        country: str | NotGiven = NOT_GIVEN,
        area_code: str | NotGiven = NOT_GIVEN,
        contains: str | NotGiven = NOT_GIVEN,
        limit: int | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AvailablePhoneNumberList:
        """Numbers you can buy now on your connected Twilio account (``country`` e.g. US)."""
        return await self._request(
            "phone_numbers.search_available",
            AvailablePhoneNumberList,
            query={
                "country": country,
                "area_code": area_code,
                "contains": contains,
                "limit": limit,
            },
            request_options=request_options,
        )

    async def purchase(
        self,
        *,
        phone_number: str,
        label: str | NotGiven | None = NOT_GIVEN,
        agent_id: int | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PurchasedPhoneNumber:
        """Buy a number on your own Twilio account and wire it up (real with any key).

        Check ``wired`` and ``routing_error`` in the result: the number can be yours
        but not yet routed.
        """
        return await self._request(
            "phone_numbers.purchase",
            PurchasedPhoneNumber,
            body={"phone_number": phone_number, "label": label, "agent_id": agent_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def assign(
        self,
        number_id: str,
        *,
        agent_id: int,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Route a number to an agent. ``number_id``: the trunk id or the number in E.164."""
        return await self._request(
            "phone_numbers.assign",
            PhoneNumber,
            path_params={"number_id": number_id},
            body={"agent_id": agent_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def reply_status(
        self, numbers: Sequence[str] | str, *, request_options: RequestOptions | None = None
    ) -> ReplyStatus:
        """Whether texts to these numbers (E.164, at most 10) come back to your inbox."""
        joined = numbers if isinstance(numbers, str) else ",".join(numbers)
        return await self._request(
            "phone_numbers.reply_status",
            ReplyStatus,
            query={"numbers": joined},
            request_options=request_options,
        )

    async def enable_replies(
        self,
        number_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> EnableRepliesResult:
        """Send texts that arrive at a number (on your Twilio account) to your inbox."""
        return await self._request(
            "phone_numbers.enable_replies",
            EnableRepliesResult,
            path_params={"number_id": number_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def get(
        self, number_id: str, *, request_options: RequestOptions | None = None
    ) -> PhoneNumber:
        """One of your inbound numbers, with its inbound config webhook and its last failure."""
        return await self._request(
            "phone_numbers.get",
            PhoneNumber,
            path_params={"number_id": number_id},
            request_options=request_options,
        )

    async def update(
        self,
        number_id: str,
        *,
        name: str | NotGiven = NOT_GIVEN,
        inbound_config_url: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Rename a number, or set its inbound config webhook. Only the fields you pass change.

        ``name``: up to 64 characters, not blank. With ``inbound_config_url`` (a public
        ``https://`` address) each inbound call first asks your server which agent answers
        and with what variables; your server has 3 seconds, and if it fails the number's own
        agent answers as usual. The first time, the result carries ``inbound_config_secret``,
        shown only once. ``inbound_config_url=None`` turns the webhook off and forgets the
        secret. The number still has to be routed to an agent (:meth:`assign`).
        """
        return await self._request(
            "phone_numbers.update",
            PhoneNumber,
            path_params={"number_id": number_id},
            body={"name": name, "inbound_config_url": inbound_config_url},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def delete(
        self, number_id: str, *, request_options: RequestOptions | None = None
    ) -> None:
        """Remove a number from NexaVoxa: its route, its trunk and its settings.

        Calls to it are no longer answered. **It does not cancel the number with your
        carrier**: a number on your Twilio account, one bought with :meth:`purchase` included,
        stays yours and Twilio bills you for it until you release it there. To use it here
        again, :meth:`register` it. This is real with a sandbox key too.
        """
        await self._request_empty(
            "phone_numbers.delete",
            path_params={"number_id": number_id},
            request_options=request_options,
        )

    async def unassign(
        self,
        number_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Stop routing a number to its agent: inbound calls to it are no longer answered.

        The number stays yours, with its name and settings; :meth:`assign` routes it again.
        Fine on a number that is not routed.
        """
        return await self._request(
            "phone_numbers.unassign",
            PhoneNumber,
            path_params={"number_id": number_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def rotate_inbound_config_secret(
        self,
        number_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> PhoneNumber:
        """Make a new inbound config signing secret, returned once in
        ``inbound_config_secret``. The old one stops working at once."""
        return await self._request(
            "phone_numbers.rotate_inbound_config_secret",
            PhoneNumber,
            path_params={"number_id": number_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def test_inbound_config(
        self,
        number_id: str,
        *,
        from_: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> InboundConfigTestResult:
        """Send your inbound config webhook a signed sample call and see what would happen.

        ``from_`` (the API's ``from``) is the caller's number in the sample, in E.164: left
        out, an example number; ``None``, a caller who hides their number. No call is placed
        and nothing is charged, but the request to your server is real, with a sandbox key
        too.
        """
        return await self._request(
            "phone_numbers.test_inbound_config",
            InboundConfigTestResult,
            path_params={"number_id": number_id},
            body={"from": from_},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )
