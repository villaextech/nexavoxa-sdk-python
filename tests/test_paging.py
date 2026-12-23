"""Paged lists: the first page, lazy fetching of the rest, cursors and filters."""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qsl

import httpx
import pytest
import respx

import nexavoxa
from nexavoxa import AsyncNexaVoxa, NexaVoxa
from nexavoxa.models import Call, CampaignResult


def call(n: int) -> dict[str, Any]:
    return {"id": f"call_{n}", "object": "call", "status": "completed"}


def page(items: list[dict[str, Any]], has_more: bool) -> httpx.Response:
    return httpx.Response(200, json={"object": "list", "data": items, "has_more": has_more})


THREE_PAGES = [
    page([call(1), call(2)], True),
    page([call(3), call(4)], True),
    page([call(5)], False),
]


def queries(route: respx.Route) -> list[dict[str, str]]:
    return [dict(parse_qsl(c.request.url.raw_path.decode().partition("?")[2])) for c in route.calls]


def test_iterating_walks_three_pages_lazily(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get("/v1/calls").mock(side_effect=THREE_PAGES)
    first = client.calls.list(status="completed", limit=2)
    # Only the first page is fetched until the loop needs more.
    assert route.call_count == 1
    assert [c.id for c in first.data] == ["call_1", "call_2"]
    assert first.has_more is True
    assert first.next_cursor == "call_2"
    assert first.items is first.data

    seen: list[str] = []
    for item in first:
        assert isinstance(item, Call)
        seen.append(item.id)
        if item.id == "call_2":
            assert route.call_count == 1
    assert seen == ["call_1", "call_2", "call_3", "call_4", "call_5"]
    assert route.call_count == 3
    assert queries(route) == [
        {"status": "completed", "limit": "2"},
        {"status": "completed", "limit": "2", "starting_after": "call_2"},
        {"status": "completed", "limit": "2", "starting_after": "call_4"},
    ]


def test_pages_one_at_a_time(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/calls").mock(side_effect=THREE_PAGES)
    first = client.calls.list()
    assert first.has_next_page()
    second = first.get_next_page()
    assert [c.id for c in second.data] == ["call_3", "call_4"]
    third = second.get_next_page()
    assert third.has_next_page() is False
    assert third.next_cursor is None
    with pytest.raises(RuntimeError, match="last page"):
        third.get_next_page()


def test_iter_pages(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/calls").mock(side_effect=THREE_PAGES)
    sizes = [len(p.data) for p in client.calls.list().iter_pages()]
    assert sizes == [2, 2, 1]


def test_explicit_starting_after_is_the_first_cursor(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/calls").mock(side_effect=THREE_PAGES[1:])
    ids = [c.id for c in client.calls.list(starting_after="call_2")]
    assert ids == ["call_3", "call_4", "call_5"]
    assert queries(route)[0] == {"starting_after": "call_2"}
    assert queries(route)[1] == {"starting_after": "call_4"}


def test_stops_on_has_more_false_even_with_a_full_page(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/agents").mock(
        return_value=page([{"id": 3, "object": "agent"}, {"id": 2}], False)
    )
    assert [a.id for a in client.agents.list(limit=2)] == [3, 2]
    assert route.call_count == 1


def test_empty_page_with_has_more_stops(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get("/v1/calls").mock(return_value=page([], True))
    assert list(client.calls.list()) == []
    assert route.call_count == 1


def test_a_repeated_page_is_an_error_not_a_loop(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get("/v1/calls").mock(return_value=page([call(1), call(2)], True))
    with pytest.raises(nexavoxa.NexaVoxaError, match="twice"):
        list(client.calls.list())


def test_integer_ids_page_by_id(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get("/v1/campaigns").mock(
        side_effect=[
            page([{"id": 9, "object": "campaign"}, {"id": 8}], True),
            page([{"id": 7}], False),
        ]
    )
    assert [c.id for c in client.campaigns.list(limit=2)] == [9, 8, 7]
    assert queries(route)[1] == {"limit": "2", "starting_after": "8"}


def test_campaign_results_page_by_the_number(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get("/v1/campaigns/7/results").mock(
        side_effect=[
            page([{"to": "+14155550100", "status": "answered"}], True),
            page([{"to": "+14155550101", "status": "pending"}], False),
        ]
    )
    rows = list(client.campaigns.results(7, limit=1))
    assert all(isinstance(r, CampaignResult) for r in rows)
    assert [r.to for r in rows] == ["+14155550100", "+14155550101"]
    second = route.calls[1].request.url.raw_path.decode()
    assert "starting_after=%2B14155550100" in second
    assert queries(route)[1] == {"limit": "1", "starting_after": "+14155550100"}


def test_paged_documents_keep_the_path(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    route = mock_api.get("/v1/knowledge-bases/kb_1/documents").mock(
        side_effect=[
            page([{"id": "a", "object": "kb_document"}], True),
            page([{"id": "b", "object": "kb_document"}], False),
        ]
    )
    assert [d.id for d in client.knowledge_bases.documents.list("kb_1")] == ["a", "b"]
    assert route.call_count == 2


def test_page_keeps_the_raw_body(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/calls").mock(
        return_value=httpx.Response(
            200, json={"object": "list", "data": [], "has_more": False, "total": 0}
        )
    )
    assert client.calls.list().raw["total"] == 0


async def test_async_for_walks_three_pages(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/calls").mock(side_effect=THREE_PAGES)
    paginator = async_client.calls.list(status="completed", limit=2)
    assert route.call_count == 0  # nothing is fetched until awaited or iterated
    ids = [c.id async for c in paginator]
    assert ids == ["call_1", "call_2", "call_3", "call_4", "call_5"]
    assert queries(route)[2] == {"status": "completed", "limit": "2", "starting_after": "call_4"}


async def test_async_await_gets_the_first_page(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    mock_api.get("/v1/calls").mock(side_effect=THREE_PAGES)
    first = await async_client.calls.list()
    assert [c.id for c in first.data] == ["call_1", "call_2"]
    second = await first.get_next_page()
    assert [c.id for c in second.data] == ["call_3", "call_4"]
    rest = [c.id async for c in second]
    assert rest == ["call_3", "call_4", "call_5"]


async def test_async_iter_pages(async_client: AsyncNexaVoxa, mock_api: respx.MockRouter) -> None:
    mock_api.get("/v1/calls").mock(side_effect=THREE_PAGES)
    first = await async_client.calls.list()
    sizes = [len(p.data) async for p in first.iter_pages()]
    assert sizes == [2, 2, 1]


async def test_async_list_checks_ids_at_once(async_client: AsyncNexaVoxa) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        async_client.knowledge_bases.documents.list("")


# -- next_starting_after: the API says where the next page starts --------------------


def cursored(items: list[dict[str, Any]], next_starting_after: str | int | None) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "object": "list",
            "data": items,
            "has_more": next_starting_after is not None,
            "next_starting_after": next_starting_after,
        },
    )


def test_next_starting_after_wins_over_the_last_id(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/calls").mock(
        side_effect=[cursored([call(1), call(2)], "cur_after_2"), cursored([call(3)], None)]
    )
    first = client.calls.list(limit=2)
    assert first.next_cursor == "cur_after_2"
    assert [c.id for c in first] == ["call_1", "call_2", "call_3"]
    assert queries(route)[1] == {"limit": "2", "starting_after": "cur_after_2"}


def test_contacts_and_messages_page_by_their_number(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    contacts = mock_api.get("/v1/contacts").mock(
        side_effect=[cursored([{"id": 320}, {"id": 318}], 318), cursored([{"id": 301}], None)]
    )
    messages = mock_api.get("/v1/messages").mock(
        side_effect=[cursored([{"id": 8125}], 8125), cursored([{"id": 8124}], None)]
    )
    assert [c.id for c in client.contacts.list(limit=2, search="maria")] == [320, 318, 301]
    assert queries(contacts)[1] == {"limit": "2", "search": "maria", "starting_after": "318"}
    assert [m.id for m in client.messages.list(number="+14155550123")] == [8125, 8124]
    assert queries(messages)[1] == {"number": "+14155550123", "starting_after": "8125"}


def test_conversations_page_by_the_opaque_cursor(
    client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/conversations").mock(
        side_effect=[
            cursored([{"id": 318}, {"id": 296}], "2026-12-02T15:14:20Z~296"),
            cursored([{"id": 12}], None),
        ]
    )
    assert [c.id for c in client.conversations.list(limit=2)] == [318, 296, 12]
    assert queries(route)[1] == {"limit": "2", "starting_after": "2026-12-02T15:14:20Z~296"}


def test_conversations_never_page_by_an_id(client: NexaVoxa, mock_api: respx.MockRouter) -> None:
    # A conversation's id is not a cursor: without next_starting_after there is no next page.
    route = mock_api.get("/v1/conversations").mock(return_value=page([{"id": 318}], True))
    first = client.conversations.list()
    assert first.next_cursor is None
    assert [c.id for c in first] == [318]
    assert route.call_count == 1


async def test_async_conversations_page_by_the_opaque_cursor(
    async_client: AsyncNexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/v1/conversations").mock(
        side_effect=[cursored([{"id": 318}], "c~318"), cursored([{"id": 12}], None)]
    )
    assert [c.id async for c in async_client.conversations.list()] == [318, 12]
    assert queries(route)[1] == {"starting_after": "c~318"}
