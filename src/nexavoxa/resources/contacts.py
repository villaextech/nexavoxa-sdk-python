from __future__ import annotations

from collections.abc import Sequence

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._types import NOT_GIVEN, NotGiven, RequestOptions
from ..models import Contact
from ..pagination import AsyncPaginator, SyncPage

__all__ = ["AsyncContactsResource", "ContactsResource"]


class ContactsResource(SyncAPIResource):
    """The people you talk to: everyone who called, texted or wrote to you, and everyone you
    added. You see your organisation's contacts; on a personal account, your own."""

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: int | NotGiven = NOT_GIVEN,
        search: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        include_visitors: bool | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[Contact]:
        """List your contacts, newest first. Filters combine and apply to every page.

        ``search``: part of a name, an email address or a tag, or at least three digits of the
        number. ``status``: ``new``, ``active``, ``customer`` or ``lost``.
        ``include_visitors=True`` also lists website-chat visitors who left neither a number
        nor an email address. Lists leave out ``notes``: :meth:`get` has them.
        """
        return self._page(
            "contacts.list",
            Contact,
            query={
                "limit": limit,
                "starting_after": starting_after,
                "search": search,
                "status": status,
                "include_visitors": include_visitors,
            },
            request_options=request_options,
        )

    def create(
        self,
        *,
        phone: str | NotGiven | None = NOT_GIVEN,
        email: str | NotGiven | None = NOT_GIVEN,
        name: str | NotGiven | None = NOT_GIVEN,
        notes: str | NotGiven | None = NOT_GIVEN,
        tags: Sequence[str] | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Contact:
        """Add a contact, with a ``phone`` number (E.164), an ``email`` address or both.

        If you already have them, nothing is written: you get the contact you have, unchanged,
        with ``created`` false (``True`` for a new one). A contact matches on the phone number
        first, then on the email address, so when ``phone`` is new but ``email`` is on another
        contact, that contact comes back and the new number is not stored. Change a contact
        with :meth:`update`; its phone number can't be changed later.

        ``tags``: up to 20 labels of your own, 32 characters each. ``notes``: up to 10,000
        characters.
        """
        return self._request(
            "contacts.create",
            Contact,
            body={"phone": phone, "email": email, "name": name, "notes": notes, "tags": tags},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def get(self, contact_id: int, *, request_options: RequestOptions | None = None) -> Contact:
        """Get a contact, with their notes.

        ``sms_opted_out`` is true after they replied STOP. What you said to each other is
        ``conversations.get`` with this same id.
        """
        return self._request(
            "contacts.get",
            Contact,
            path_params={"contact_id": contact_id},
            request_options=request_options,
        )

    def update(
        self,
        contact_id: int,
        *,
        name: str | NotGiven | None = NOT_GIVEN,
        email: str | NotGiven | None = NOT_GIVEN,
        notes: str | NotGiven | None = NOT_GIVEN,
        tags: Sequence[str] | NotGiven | None = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Contact:
        """Change a contact. Only the fields you pass change.

        ``None`` clears ``name``, ``email``, ``notes`` or ``tags``. ``tags`` replaces all of
        them. ``status``: ``new``, ``active``, ``customer`` or ``lost`` (it also moves by
        itself: to ``active`` when they get in touch again, to ``customer`` when a call is
        booked or a payment is paid, never out of ``lost``). An email address that another
        contact has is a 409 ``conflict``. The phone number and a STOP can't be changed.
        """
        return self._request(
            "contacts.update",
            Contact,
            path_params={"contact_id": contact_id},
            body={"name": name, "email": email, "notes": notes, "tags": tags, "status": status},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def delete(self, contact_id: int, *, request_options: RequestOptions | None = None) -> None:
        """Delete a contact, with their messages and notes, for good.

        Their calls stay in your call history (``calls.erase`` erases one). In an
        organisation, the key's owner must be an organisation admin. Someone who replied STOP
        keeps a contact with nothing but their number and the STOP, so that no later text
        can reach them.
        """
        self._request_empty(
            "contacts.delete",
            path_params={"contact_id": contact_id},
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncContactsResource(AsyncAPIResource):
    """The people you talk to: everyone who called, texted or wrote to you, and everyone you
    added. You see your organisation's contacts; on a personal account, your own."""

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: int | NotGiven = NOT_GIVEN,
        search: str | NotGiven = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        include_visitors: bool | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[Contact]:
        """List your contacts, newest first. Filters combine and apply to every page.

        ``search``: part of a name, an email address or a tag, or at least three digits of the
        number. ``status``: ``new``, ``active``, ``customer`` or ``lost``.
        ``include_visitors=True`` also lists website-chat visitors who left neither a number
        nor an email address. Lists leave out ``notes``: :meth:`get` has them.
        """
        return self._page(
            "contacts.list",
            Contact,
            query={
                "limit": limit,
                "starting_after": starting_after,
                "search": search,
                "status": status,
                "include_visitors": include_visitors,
            },
            request_options=request_options,
        )

    async def create(
        self,
        *,
        phone: str | NotGiven | None = NOT_GIVEN,
        email: str | NotGiven | None = NOT_GIVEN,
        name: str | NotGiven | None = NOT_GIVEN,
        notes: str | NotGiven | None = NOT_GIVEN,
        tags: Sequence[str] | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Contact:
        """Add a contact, with a ``phone`` number (E.164), an ``email`` address or both.

        If you already have them, nothing is written: you get the contact you have, unchanged,
        with ``created`` false (``True`` for a new one). A contact matches on the phone number
        first, then on the email address, so when ``phone`` is new but ``email`` is on another
        contact, that contact comes back and the new number is not stored. Change a contact
        with :meth:`update`; its phone number can't be changed later.

        ``tags``: up to 20 labels of your own, 32 characters each. ``notes``: up to 10,000
        characters.
        """
        return await self._request(
            "contacts.create",
            Contact,
            body={"phone": phone, "email": email, "name": name, "notes": notes, "tags": tags},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def get(
        self, contact_id: int, *, request_options: RequestOptions | None = None
    ) -> Contact:
        """Get a contact, with their notes.

        ``sms_opted_out`` is true after they replied STOP. What you said to each other is
        ``conversations.get`` with this same id.
        """
        return await self._request(
            "contacts.get",
            Contact,
            path_params={"contact_id": contact_id},
            request_options=request_options,
        )

    async def update(
        self,
        contact_id: int,
        *,
        name: str | NotGiven | None = NOT_GIVEN,
        email: str | NotGiven | None = NOT_GIVEN,
        notes: str | NotGiven | None = NOT_GIVEN,
        tags: Sequence[str] | NotGiven | None = NOT_GIVEN,
        status: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Contact:
        """Change a contact. Only the fields you pass change.

        ``None`` clears ``name``, ``email``, ``notes`` or ``tags``. ``tags`` replaces all of
        them. ``status``: ``new``, ``active``, ``customer`` or ``lost`` (it also moves by
        itself: to ``active`` when they get in touch again, to ``customer`` when a call is
        booked or a payment is paid, never out of ``lost``). An email address that another
        contact has is a 409 ``conflict``. The phone number and a STOP can't be changed.
        """
        return await self._request(
            "contacts.update",
            Contact,
            path_params={"contact_id": contact_id},
            body={"name": name, "email": email, "notes": notes, "tags": tags, "status": status},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def delete(
        self, contact_id: int, *, request_options: RequestOptions | None = None
    ) -> None:
        """Delete a contact, with their messages and notes, for good.

        Their calls stay in your call history (``calls.erase`` erases one). In an
        organisation, the key's owner must be an organisation admin. Someone who replied STOP
        keeps a contact with nothing but their number and the STOP, so that no later text
        can reach them.
        """
        await self._request_empty(
            "contacts.delete",
            path_params={"contact_id": contact_id},
            request_options=request_options,
        )
