from __future__ import annotations

from collections.abc import Mapping, Sequence

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._constants import DEFAULT_WEBHOOK_TOLERANCE
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from .._webhook_signature import verify_webhook
from ..models import (
    WebhookDelivery,
    WebhookEndpoint,
    WebhookEndpointList,
    WebhookEvent,
    WebhookEventTypeList,
    WebhookTestResult,
)
from ..pagination import AsyncPaginator, SyncPage

__all__ = ["AsyncWebhooksResource", "WebhooksResource"]


class WebhooksResource(SyncAPIResource):
    """Webhook endpoints: a signed POST to your URL when a call or campaign changes."""

    def create(
        self,
        *,
        url: str,
        events: Sequence[str] | NotGiven = NOT_GIVEN,
        description: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookEndpoint:
        """Subscribe a URL (public ``https://``) to events (``["*"]`` for all, now and later).

        The response's ``secret`` (``whsec_...``) is shown once: store it, it verifies every
        delivery (see :meth:`verify`).
        """
        return self._request(
            "webhooks.create",
            WebhookEndpoint,
            body={"url": url, "events": events, "description": description},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(self, *, request_options: RequestOptions | None = None) -> WebhookEndpointList:
        """List your webhook endpoints."""
        return self._request("webhooks.list", WebhookEndpointList, request_options=request_options)

    def list_event_types(
        self, *, request_options: RequestOptions | None = None
    ) -> WebhookEventTypeList:
        """Every event you can subscribe to, and what it means."""
        return self._request(
            "webhooks.list_event_types", WebhookEventTypeList, request_options=request_options
        )

    def update(
        self,
        endpoint_id: str,
        *,
        url: str | NotGiven = NOT_GIVEN,
        events: Sequence[str] | NotGiven = NOT_GIVEN,
        enabled: bool | NotGiven = NOT_GIVEN,
        description: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookEndpoint:
        """Change a webhook endpoint. Only the fields you pass change.

        ``enabled=True`` also turns back on an endpoint the API switched off after
        repeated failures. The signing secret stays the same.
        """
        return self._request(
            "webhooks.update",
            WebhookEndpoint,
            path_params={"endpoint_id": endpoint_id},
            body={"url": url, "events": events, "enabled": enabled, "description": description},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def delete(self, endpoint_id: str, *, request_options: RequestOptions | None = None) -> None:
        """Remove a webhook endpoint."""
        self._request_empty(
            "webhooks.delete",
            path_params={"endpoint_id": endpoint_id},
            request_options=request_options,
        )

    def list_deliveries(
        self,
        endpoint_id: str,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[WebhookDelivery]:
        """What was sent to this endpoint and what came back, newest first.

        ``status``: ``pending``, ``succeeded`` or ``failed``.
        """
        return self._page(
            "webhooks.list_deliveries",
            WebhookDelivery,
            path_params={"endpoint_id": endpoint_id},
            query={"limit": limit, "starting_after": starting_after, "status": status},
            request_options=request_options,
        )

    def retry_delivery(
        self,
        endpoint_id: str,
        delivery_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookDelivery:
        """Send a delivery again, now."""
        return self._request(
            "webhooks.retry_delivery",
            WebhookDelivery,
            path_params={"endpoint_id": endpoint_id, "delivery_id": delivery_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def rotate_secret(
        self,
        endpoint_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookEndpoint:
        """Make a new signing secret (returned once in ``secret``). The old one stops
        working at once."""
        return self._request(
            "webhooks.rotate_secret",
            WebhookEndpoint,
            path_params={"endpoint_id": endpoint_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def test(
        self,
        endpoint_id: str,
        *,
        event: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookTestResult:
        """Send a signed sample ``event`` (``call.ended`` by default) to the endpoint."""
        return self._request(
            "webhooks.test",
            WebhookTestResult,
            path_params={"endpoint_id": endpoint_id},
            query={"event": event},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def verify(
        self,
        payload: bytes | str,
        signature_header: str | Mapping[str, str] | None,
        secret: str,
        *,
        tolerance: float = DEFAULT_WEBHOOK_TOLERANCE,
    ) -> WebhookEvent:
        """Check a delivery's ``X-NexaVoxa-Signature`` and return its event.

        Pass the raw request body (not re-serialised JSON), the header's value (or all the
        request's headers) and the endpoint's ``whsec_...`` secret. Raises
        :class:`~nexavoxa.WebhookVerificationError` unless the signature matches and was
        made within ``tolerance`` seconds. Works offline; the same as
        :func:`nexavoxa.verify_webhook`.
        """
        return verify_webhook(payload, signature_header, secret, tolerance=tolerance)


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncWebhooksResource(AsyncAPIResource):
    """Webhook endpoints: a signed POST to your URL when a call or campaign changes."""

    async def create(
        self,
        *,
        url: str,
        events: Sequence[str] | NotGiven = NOT_GIVEN,
        description: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookEndpoint:
        """Subscribe a URL (public ``https://``) to events (``["*"]`` for all, now and later).

        The response's ``secret`` (``whsec_...``) is shown once: store it, it verifies every
        delivery (see :meth:`verify`).
        """
        return await self._request(
            "webhooks.create",
            WebhookEndpoint,
            body={"url": url, "events": events, "description": description},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def list(self, *, request_options: RequestOptions | None = None) -> WebhookEndpointList:
        """List your webhook endpoints."""
        return await self._request(
            "webhooks.list", WebhookEndpointList, request_options=request_options
        )

    async def list_event_types(
        self, *, request_options: RequestOptions | None = None
    ) -> WebhookEventTypeList:
        """Every event you can subscribe to, and what it means."""
        return await self._request(
            "webhooks.list_event_types", WebhookEventTypeList, request_options=request_options
        )

    async def update(
        self,
        endpoint_id: str,
        *,
        url: str | NotGiven = NOT_GIVEN,
        events: Sequence[str] | NotGiven = NOT_GIVEN,
        enabled: bool | NotGiven = NOT_GIVEN,
        description: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookEndpoint:
        """Change a webhook endpoint. Only the fields you pass change.

        ``enabled=True`` also turns back on an endpoint the API switched off after
        repeated failures. The signing secret stays the same.
        """
        return await self._request(
            "webhooks.update",
            WebhookEndpoint,
            path_params={"endpoint_id": endpoint_id},
            body={"url": url, "events": events, "enabled": enabled, "description": description},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def delete(
        self, endpoint_id: str, *, request_options: RequestOptions | None = None
    ) -> None:
        """Remove a webhook endpoint."""
        await self._request_empty(
            "webhooks.delete",
            path_params={"endpoint_id": endpoint_id},
            request_options=request_options,
        )

    def list_deliveries(
        self,
        endpoint_id: str,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[WebhookDelivery]:
        """What was sent to this endpoint and what came back, newest first.

        ``status``: ``pending``, ``succeeded`` or ``failed``.
        """
        return self._page(
            "webhooks.list_deliveries",
            WebhookDelivery,
            path_params={"endpoint_id": endpoint_id},
            query={"limit": limit, "starting_after": starting_after, "status": status},
            request_options=request_options,
        )

    async def retry_delivery(
        self,
        endpoint_id: str,
        delivery_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookDelivery:
        """Send a delivery again, now."""
        return await self._request(
            "webhooks.retry_delivery",
            WebhookDelivery,
            path_params={"endpoint_id": endpoint_id, "delivery_id": delivery_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def rotate_secret(
        self,
        endpoint_id: str,
        *,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookEndpoint:
        """Make a new signing secret (returned once in ``secret``). The old one stops
        working at once."""
        return await self._request(
            "webhooks.rotate_secret",
            WebhookEndpoint,
            path_params={"endpoint_id": endpoint_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def test(
        self,
        endpoint_id: str,
        *,
        event: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> WebhookTestResult:
        """Send a signed sample ``event`` (``call.ended`` by default) to the endpoint."""
        return await self._request(
            "webhooks.test",
            WebhookTestResult,
            path_params={"endpoint_id": endpoint_id},
            query={"event": event},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def verify(
        self,
        payload: bytes | str,
        signature_header: str | Mapping[str, str] | None,
        secret: str,
        *,
        tolerance: float = DEFAULT_WEBHOOK_TOLERANCE,
    ) -> WebhookEvent:
        """Check a delivery's ``X-NexaVoxa-Signature`` and return its event.

        Pass the raw request body (not re-serialised JSON), the header's value (or all the
        request's headers) and the endpoint's ``whsec_...`` secret. Raises
        :class:`~nexavoxa.WebhookVerificationError` unless the signature matches and was
        made within ``tolerance`` seconds. Works offline; the same as
        :func:`nexavoxa.verify_webhook`.
        """
        return verify_webhook(payload, signature_header, secret, tolerance=tolerance)
