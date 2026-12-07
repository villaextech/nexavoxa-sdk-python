from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import Campaign, CampaignResult
from ..pagination import AsyncPaginator, SyncPage

if TYPE_CHECKING:
    from ..params import CampaignContactParam

__all__ = ["AsyncCampaignsResource", "CampaignsResource"]


class CampaignsResource(SyncAPIResource):
    """Call a list of contacts with one agent and follow the results."""

    def create(
        self,
        *,
        name: str,
        agent_id: int,
        contacts: Sequence[CampaignContactParam],
        from_trunk_id: str | NotGiven | None = NOT_GIVEN,
        scheduled_at: str | datetime | NotGiven | None = NOT_GIVEN,
        max_concurrent_calls: int | NotGiven = NOT_GIVEN,
        max_retries: int | NotGiven = NOT_GIVEN,
        start: bool | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Create a campaign: a draft unless ``start=True`` (then it starts, or is scheduled
        for ``scheduled_at``, an ISO 8601 time with a zone or an aware datetime).

        ``contacts``: 1 to 10,000 dicts, each ``{"to": "+14155550100", "name": ...,
        "email": ..., "variables": {...}}``. The agent must have ``max_duration_secs`` set.
        """
        return self._request(
            "campaigns.create",
            Campaign,
            body={
                "name": name,
                "agent_id": agent_id,
                "contacts": contacts,
                "from_trunk_id": from_trunk_id,
                "scheduled_at": scheduled_at,
                "max_concurrent_calls": max_concurrent_calls,
                "max_retries": max_retries,
                "start": start,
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
    ) -> SyncPage[Campaign]:
        """List your campaigns, newest first, with status and progress counts."""
        return self._page(
            "campaigns.list",
            Campaign,
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    def get(self, campaign_id: int, *, request_options: RequestOptions | None = None) -> Campaign:
        """Get a campaign: status and progress."""
        return self._request(
            "campaigns.get",
            Campaign,
            path_params={"campaign_id": campaign_id},
            request_options=request_options,
        )

    def delete(self, campaign_id: int, *, request_options: RequestOptions | None = None) -> None:
        """Delete a campaign that is not running."""
        self._request_empty(
            "campaigns.delete",
            path_params={"campaign_id": campaign_id},
            request_options=request_options,
        )

    def start(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Start a draft campaign (or schedule it, if it has a ``scheduled_at``)."""
        return self._request(
            "campaigns.start",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def pause(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Pause a running campaign. Calls in progress finish."""
        return self._request(
            "campaigns.pause",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def resume(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Resume a paused campaign."""
        return self._request(
            "campaigns.resume",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def cancel(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Cancel a campaign: nothing more is dialled; calls in progress finish."""
        return self._request(
            "campaigns.cancel",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def results(
        self,
        campaign_id: int,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[CampaignResult]:
        """One row per contact, in the order given: how it went.

        Pages start after a contact's ``to`` (the library does this for you).
        """
        return self._page(
            "campaigns.results",
            CampaignResult,
            path_params={"campaign_id": campaign_id},
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncCampaignsResource(AsyncAPIResource):
    """Call a list of contacts with one agent and follow the results."""

    async def create(
        self,
        *,
        name: str,
        agent_id: int,
        contacts: Sequence[CampaignContactParam],
        from_trunk_id: str | NotGiven | None = NOT_GIVEN,
        scheduled_at: str | datetime | NotGiven | None = NOT_GIVEN,
        max_concurrent_calls: int | NotGiven = NOT_GIVEN,
        max_retries: int | NotGiven = NOT_GIVEN,
        start: bool | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Create a campaign: a draft unless ``start=True`` (then it starts, or is scheduled
        for ``scheduled_at``, an ISO 8601 time with a zone or an aware datetime).

        ``contacts``: 1 to 10,000 dicts, each ``{"to": "+14155550100", "name": ...,
        "email": ..., "variables": {...}}``. The agent must have ``max_duration_secs`` set.
        """
        return await self._request(
            "campaigns.create",
            Campaign,
            body={
                "name": name,
                "agent_id": agent_id,
                "contacts": contacts,
                "from_trunk_id": from_trunk_id,
                "scheduled_at": scheduled_at,
                "max_concurrent_calls": max_concurrent_calls,
                "max_retries": max_retries,
                "start": start,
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
    ) -> AsyncPaginator[Campaign]:
        """List your campaigns, newest first, with status and progress counts."""
        return self._page(
            "campaigns.list",
            Campaign,
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    async def get(
        self, campaign_id: int, *, request_options: RequestOptions | None = None
    ) -> Campaign:
        """Get a campaign: status and progress."""
        return await self._request(
            "campaigns.get",
            Campaign,
            path_params={"campaign_id": campaign_id},
            request_options=request_options,
        )

    async def delete(
        self, campaign_id: int, *, request_options: RequestOptions | None = None
    ) -> None:
        """Delete a campaign that is not running."""
        await self._request_empty(
            "campaigns.delete",
            path_params={"campaign_id": campaign_id},
            request_options=request_options,
        )

    async def start(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Start a draft campaign (or schedule it, if it has a ``scheduled_at``)."""
        return await self._request(
            "campaigns.start",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def pause(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Pause a running campaign. Calls in progress finish."""
        return await self._request(
            "campaigns.pause",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def resume(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Resume a paused campaign."""
        return await self._request(
            "campaigns.resume",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def cancel(
        self,
        campaign_id: int,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Campaign:
        """Cancel a campaign: nothing more is dialled; calls in progress finish."""
        return await self._request(
            "campaigns.cancel",
            Campaign,
            path_params={"campaign_id": campaign_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def results(
        self,
        campaign_id: int,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[CampaignResult]:
        """One row per contact, in the order given: how it went.

        Pages start after a contact's ``to`` (the library does this for you).
        """
        return self._page(
            "campaigns.results",
            CampaignResult,
            path_params={"campaign_id": campaign_id},
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )
