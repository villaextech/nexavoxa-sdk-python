"""Uploading knowledge-base documents from a path, bytes, a file object or a tuple."""

from __future__ import annotations

import email.parser
import email.policy
import io
from pathlib import Path

import httpx
import pytest
import respx

from nexavoxa import NexaVoxa
from nexavoxa._files import encode_multipart, guess_content_type

from .conftest import FakeClock, make_async_client, make_client

DOC = {"id": "hours", "object": "kb_document", "status": "pending"}
UPLOAD = "/v1/knowledge-bases/kb_1/documents/upload"


def parts(request: httpx.Request) -> dict[str, tuple[str | None, str | None, bytes]]:
    """``{field: (filename, content_type, bytes)}`` from a multipart request."""
    raw = f"Content-Type: {request.headers['content-type']}\r\n\r\n".encode() + request.content
    message = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(raw)
    found: dict[str, tuple[str | None, str | None, bytes]] = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        filename = part.get_filename()
        ctype = part.get_content_type() if part.get("content-type") else None
        payload = part.get_payload(decode=True)
        assert isinstance(name, str)
        assert isinstance(payload, bytes)
        found[name] = (filename, ctype, payload)
    return found


@pytest.fixture
def upload_route(mock_api: respx.MockRouter) -> respx.Route:
    return mock_api.post(UPLOAD).mock(return_value=httpx.Response(202, json=DOC))


def test_upload_from_a_path(client: NexaVoxa, upload_route: respx.Route, tmp_path: Path) -> None:
    path = tmp_path / "hours.md"
    path.write_bytes(b"# Hours\n9 to 5")
    doc = client.knowledge_bases.documents.upload("kb_1", path, title="Hours", doc_id="hours")
    assert doc.id == "hours"
    found = parts(upload_route.calls.last.request)
    assert found["file"] == ("hours.md", "text/markdown", b"# Hours\n9 to 5")
    assert found["title"][2] == b"Hours"
    assert found["doc_id"][2] == b"hours"


def test_upload_from_a_str_path(
    client: NexaVoxa, upload_route: respx.Route, tmp_path: Path
) -> None:
    path = tmp_path / "manual.pdf"
    path.write_bytes(b"%PDF-1.4 fake")
    client.knowledge_bases.documents.upload("kb_1", str(path))
    assert parts(upload_route.calls.last.request)["file"][:2] == ("manual.pdf", "application/pdf")


def test_upload_bytes_needs_a_filename(client: NexaVoxa, upload_route: respx.Route) -> None:
    with pytest.raises(ValueError, match="filename"):
        client.knowledge_bases.documents.upload("kb_1", b"hello")
    assert upload_route.call_count == 0
    client.knowledge_bases.documents.upload("kb_1", b"hello", filename="notes.txt")
    assert parts(upload_route.calls.last.request)["file"] == ("notes.txt", "text/plain", b"hello")


def test_upload_a_file_object(client: NexaVoxa, upload_route: respx.Route, tmp_path: Path) -> None:
    path = tmp_path / "faq.txt"
    path.write_bytes("Café opens at 9.".encode())
    with path.open("rb") as f:
        client.knowledge_bases.documents.upload("kb_1", f)
    found = parts(upload_route.calls.last.request)
    assert found["file"] == ("faq.txt", "text/plain", "Café opens at 9.".encode())
    assert "title" not in found


def test_upload_an_unnamed_stream(client: NexaVoxa, upload_route: respx.Route) -> None:
    client.knowledge_bases.documents.upload(
        "kb_1", io.BytesIO(b"data"), filename="a.txt", content_type="text/plain; charset=utf-8"
    )
    assert parts(upload_route.calls.last.request)["file"][0] == "a.txt"
    assert b"Content-Type: text/plain; charset=utf-8" in upload_route.calls.last.request.content


def test_upload_a_tuple(client: NexaVoxa, upload_route: respx.Route) -> None:
    client.knowledge_bases.documents.upload("kb_1", ("guide.md", b"# Guide", "text/markdown"))
    assert parts(upload_route.calls.last.request)["file"] == (
        "guide.md",
        "text/markdown",
        b"# Guide",
    )
    client.knowledge_bases.documents.upload("kb_1", ("guide.txt", io.BytesIO(b"x")))
    assert parts(upload_route.calls.last.request)["file"] == ("guide.txt", "text/plain", b"x")


def test_text_mode_file_is_refused(client: NexaVoxa, tmp_path: Path) -> None:
    path = tmp_path / "t.txt"
    path.write_text("x", encoding="utf-8")
    with path.open("r", encoding="utf-8") as f, pytest.raises(TypeError, match="binary"):
        client.knowledge_bases.documents.upload("kb_1", f)  # type: ignore[arg-type]


def test_upload_sends_content_length(client: NexaVoxa, upload_route: respx.Route) -> None:
    client.knowledge_bases.documents.upload("kb_1", b"x" * 1000, filename="big.txt")
    request = upload_route.calls.last.request
    assert int(request.headers["content-length"]) == len(request.content) > 1000


def test_a_retried_upload_sends_identical_bytes(
    clock: FakeClock, client: NexaVoxa, mock_api: respx.MockRouter
) -> None:
    route = mock_api.post(UPLOAD).mock(
        side_effect=[httpx.Response(503, json={}), httpx.Response(202, json=DOC)]
    )
    client.knowledge_bases.documents.upload("kb_1", b"hello", filename="a.txt")
    first, second = (c.request for c in route.calls)
    # The API's Idempotency-Key check compares bodies byte for byte, boundary included.
    assert first.content == second.content
    assert first.headers["content-type"] == second.headers["content-type"]
    assert first.headers["idempotency-key"] == second.headers["idempotency-key"]


def test_filenames_are_escaped() -> None:
    body, _ = encode_multipart(
        fields={},
        file_field="file",
        filename='we"ird\r\nname.txt',
        data=b"x",
        content_type="text/plain",
        boundary="b",
    )
    assert b'filename="we%22ird%0D%0Aname.txt"' in body


@pytest.mark.parametrize(
    ("name", "ctype"),
    [
        ("a.pdf", "application/pdf"),
        ("a.PDF", "application/pdf"),
        ("a.txt", "text/plain"),
        ("a.md", "text/markdown"),
        ("a.markdown", "text/markdown"),
        ("a.unknownext", "application/octet-stream"),
    ],
)
def test_content_type_guess(name: str, ctype: str) -> None:
    assert guess_content_type(name) == ctype


def boundary_of(request: httpx.Request) -> str:
    return request.headers["content-type"].split("boundary=", 1)[1]


def test_a_keyed_upload_is_byte_identical_from_another_process(
    clock: FakeClock, mock_api: respx.MockRouter
) -> None:
    # Two separate clients stand in for two processes sending the same upload with the
    # same key: the API's fingerprint (sha256 of the body) must match, so the boundary
    # comes from the key, not from chance.
    route = mock_api.post(UPLOAD).mock(return_value=httpx.Response(202, json=DOC))
    for _ in range(2):
        with make_client(clock) as client:
            client.knowledge_bases.documents.upload(
                "kb_1", b"same file", filename="a.txt", title="A", idempotency_key="upload-77"
            )
    first, second = (c.request for c in route.calls)
    assert first.content == second.content
    assert first.headers["content-type"] == second.headers["content-type"]
    assert boundary_of(first).startswith("nexavoxa-")


def test_different_keys_give_different_boundaries(
    client: NexaVoxa, upload_route: respx.Route
) -> None:
    client.knowledge_bases.documents.upload("kb_1", b"x", filename="a.txt", idempotency_key="k1")
    client.knowledge_bases.documents.upload("kb_1", b"x", filename="a.txt", idempotency_key="k2")
    first, second = (boundary_of(c.request) for c in upload_route.calls)
    assert first != second


def test_without_a_key_the_boundary_is_random(client: NexaVoxa, upload_route: respx.Route) -> None:
    client.knowledge_bases.documents.upload("kb_1", b"x", filename="a.txt")
    client.knowledge_bases.documents.upload("kb_1", b"x", filename="a.txt")
    first, second = (boundary_of(c.request) for c in upload_route.calls)
    assert first != second


def test_a_derived_boundary_never_appears_in_the_file() -> None:
    from nexavoxa._files import _choose_boundary  # pyright: ignore[reportPrivateUsage]

    clash = f"--{_choose_boundary('k', [])}".encode()
    body, ctype = encode_multipart(
        fields={},
        file_field="file",
        filename="a.txt",
        data=b"before " + clash + b" after",
        content_type="text/plain",
        boundary_seed="k",
    )
    boundary = ctype.split("boundary=", 1)[1]
    assert f"--{boundary}".encode() != clash
    assert body.count(f"--{boundary}".encode()) == 2  # the part and the closing marker
    # Still the same in every process: the fallback is derived too.
    again, _ = encode_multipart(
        fields={},
        file_field="file",
        filename="a.txt",
        data=b"before " + clash + b" after",
        content_type="text/plain",
        boundary_seed="k",
    )
    assert again == body


async def test_async_keyed_upload_uses_the_same_bytes_as_sync(
    clock: FakeClock, mock_api: respx.MockRouter
) -> None:
    route = mock_api.post(UPLOAD).mock(return_value=httpx.Response(202, json=DOC))
    with make_client(clock) as client:
        client.knowledge_bases.documents.upload("kb_1", b"z", filename="z.txt", idempotency_key="k")
    async with make_async_client(clock) as aclient:
        await aclient.knowledge_bases.documents.upload(
            "kb_1", b"z", filename="z.txt", idempotency_key="k"
        )
    first, second = (c.request.content for c in route.calls)
    assert first == second
