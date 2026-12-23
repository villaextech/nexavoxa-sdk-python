"""Paged lists.

A list method returns the first page. ``page.data`` holds that page's items; iterating the
page walks every item on every page, fetching the next page only when it is needed and
stopping when the API says ``has_more: false``::

    page = client.calls.list(status="completed", limit=50)
    page.data          # the first 50
    for call in page:  # all of them, page by page
        ...

The async client's list methods return an :class:`AsyncPaginator`: ``await`` it for the
first page, or ``async for`` over it for every item.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Generator, Iterator
from typing import Any, Generic, TypeVar

from .errors import NexaVoxaError
from .models import NexaVoxaModel

__all__ = ["AsyncPage", "AsyncPaginator", "SyncPage"]

M = TypeVar("M", bound=NexaVoxaModel)


def _check_progress(previous_cursor: str, next_cursor: str | None) -> None:
    # A page that would start after the same item again would loop forever.
    if next_cursor is not None and next_cursor == previous_cursor:
        msg = f"The API returned the page after {previous_cursor!r} twice; stopping."
        raise NexaVoxaError(msg)


class _BasePage(Generic[M]):
    data: list[M]
    has_more: bool

    def __init__(
        self,
        *,
        data: list[M],
        has_more: bool,
        raw: dict[str, Any],
        cursor_field: str | None,
        request_id: str | None,
    ) -> None:
        self.data = data
        self.has_more = has_more
        self.raw = raw
        self._cursor_field = cursor_field
        self.request_id = request_id

    @property
    def items(self) -> list[M]:
        """This page's items (the same as ``data``)."""
        return self.data

    @property
    def next_cursor(self) -> str | None:
        """The ``starting_after`` for the next page, or ``None`` on the last page.

        The list's own ``next_starting_after``. When the API leaves it out, the last item's
        id (for campaign results, its ``to``).
        """
        if not self.has_more or not self.data:
            return None
        value: object = self.raw.get("next_starting_after")
        if value is None and self._cursor_field is not None:
            value = getattr(self.data[-1], self._cursor_field, None)
        if value is None:
            return None
        return str(value)

    def has_next_page(self) -> bool:
        return self.next_cursor is not None

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(items={len(self.data)}, has_more={self.has_more}, "
            f"next_cursor={self.next_cursor!r})"
        )


class SyncPage(_BasePage[M]):
    """One page of a list. Iterate it for every item on every page."""

    def __init__(
        self,
        *,
        data: list[M],
        has_more: bool,
        raw: dict[str, Any],
        cursor_field: str | None,
        request_id: str | None,
        fetch_page: Callable[[str], SyncPage[M]],
    ) -> None:
        super().__init__(
            data=data,
            has_more=has_more,
            raw=raw,
            cursor_field=cursor_field,
            request_id=request_id,
        )
        self._fetch_page = fetch_page

    def get_next_page(self) -> SyncPage[M]:
        """Fetch the next page. Raises ``RuntimeError`` when this is the last page."""
        cursor = self.next_cursor
        if cursor is None:
            msg = "This is the last page: check has_next_page() first."
            raise RuntimeError(msg)
        return self._fetch_page(cursor)

    def iter_pages(self) -> Iterator[SyncPage[M]]:
        """This page, then each following page, fetched as the loop reaches it."""
        page: SyncPage[M] = self
        while True:
            yield page
            cursor = page.next_cursor
            if cursor is None:
                return
            page = page.get_next_page()
            _check_progress(cursor, page.next_cursor)

    def __iter__(self) -> Iterator[M]:
        for page in self.iter_pages():
            yield from page.data


class AsyncPage(_BasePage[M]):
    """One page of a list, from the async client. ``async for`` it for every item."""

    def __init__(
        self,
        *,
        data: list[M],
        has_more: bool,
        raw: dict[str, Any],
        cursor_field: str | None,
        request_id: str | None,
        fetch_page: Callable[[str], Awaitable[AsyncPage[M]]],
    ) -> None:
        super().__init__(
            data=data,
            has_more=has_more,
            raw=raw,
            cursor_field=cursor_field,
            request_id=request_id,
        )
        self._fetch_page = fetch_page

    async def get_next_page(self) -> AsyncPage[M]:
        cursor = self.next_cursor
        if cursor is None:
            msg = "This is the last page: check has_next_page() first."
            raise RuntimeError(msg)
        return await self._fetch_page(cursor)

    async def iter_pages(self) -> AsyncIterator[AsyncPage[M]]:
        """This page, then each following page, fetched as the loop reaches it."""
        page: AsyncPage[M] = self
        while True:
            yield page
            cursor = page.next_cursor
            if cursor is None:
                return
            page = await page.get_next_page()
            _check_progress(cursor, page.next_cursor)

    async def __aiter__(self) -> AsyncIterator[M]:
        async for page in self.iter_pages():
            for item in page.data:
                yield item


class AsyncPaginator(Generic[M]):
    """What the async client's list methods return.

    ``await`` it for the first :class:`AsyncPage`, or ``async for`` over it for every item
    on every page. Nothing is fetched until you do one or the other.
    """

    def __init__(self, fetch_first: Callable[[], Awaitable[AsyncPage[M]]]) -> None:
        self._fetch_first = fetch_first

    def __await__(self) -> Generator[Any, None, AsyncPage[M]]:
        return self._fetch_first().__await__()

    async def __aiter__(self) -> AsyncIterator[M]:
        page = await self._fetch_first()
        async for item in page:
            yield item
