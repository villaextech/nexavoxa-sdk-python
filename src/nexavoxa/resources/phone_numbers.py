from __future__ import annotations

from collections.abc import Sequence

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import (
    AvailablePhoneNumberList,
    EnableRepliesResult,
    PhoneNumber,
    PhoneNumberList,
    PurchasedPhoneNumber,
    ReplyStatus,
)

__all__ = ["AsyncPhoneNumbersResource", "PhoneNumbersResource"]


class PhoneNumbersResource(SyncAPIResource):
    """Inbound numbers: find and buy them, register your own, route each to an agent."""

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


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncPhoneNumbersResource(AsyncAPIResource):
    """Inbound numbers: find and buy them, register your own, route each to an agent."""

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
