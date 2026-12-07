from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from .._base_client import AsyncAPIResource, SyncAPIResource
from .._files import encode_multipart, read_file
from .._types import NOT_GIVEN, FileInput, NotGiven, RequestOptions
from ..models import KnowledgeBase, KnowledgeBaseDocument
from ..pagination import AsyncPaginator, SyncPage

if TYPE_CHECKING:
    from .._client import AsyncNexaVoxa, NexaVoxa

__all__ = [
    "AsyncDocumentsResource",
    "AsyncKnowledgeBasesResource",
    "DocumentsResource",
    "KnowledgeBasesResource",
]


class DocumentsResource(SyncAPIResource):
    """A knowledge base's documents: text, web pages and uploaded files."""

    def list(
        self,
        kb_id: str,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[KnowledgeBaseDocument]:
        """List a knowledge base's documents, newest first."""
        return self._page(
            "knowledge_bases.documents.list",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id},
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    def add(
        self,
        kb_id: str,
        *,
        text: str | NotGiven = NOT_GIVEN,
        url: str | NotGiven = NOT_GIVEN,
        title: str | NotGiven | None = NOT_GIVEN,
        doc_id: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> KnowledgeBaseDocument:
        """Add a document: ``text`` (indexed now, ``ready``) or a ``url`` (read and indexed
        in the background, ``pending``; the URL is the document's id). One of the two.
        """
        return self._request(
            "knowledge_bases.documents.add",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id},
            body={"text": text, "url": url, "title": title, "doc_id": doc_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def upload(
        self,
        kb_id: str,
        file: FileInput,
        *,
        filename: str | None = None,
        content_type: str | None = None,
        title: str | NotGiven = NOT_GIVEN,
        doc_id: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> KnowledgeBaseDocument:
        """Upload a PDF, .txt or .md file (up to 10 MB) to index in the background.

        ``file`` is a path, the bytes, an open binary file, or a ``(filename, content)``
        or ``(filename, content, content_type)`` tuple. ``filename`` is needed with bytes;
        the content type is guessed from it unless you pass ``content_type``.
        """
        name, data, ctype = read_file(file, filename=filename, content_type=content_type)
        fields: dict[str, str] = {}
        if not isinstance(title, NotGiven):
            fields["title"] = title
        if not isinstance(doc_id, NotGiven):
            fields["doc_id"] = doc_id
        # Built once. With your own idempotency_key the boundary comes from it, so the
        # same upload sent again from anywhere is the same bytes.
        body, multipart_type = encode_multipart(
            fields=fields,
            file_field="file",
            filename=name,
            data=data,
            content_type=ctype,
            boundary_seed=idempotency_key,
        )
        return self._request(
            "knowledge_bases.documents.upload",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id},
            content=body,
            content_type=multipart_type,
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def get(
        self, kb_id: str, doc_id: str, *, request_options: RequestOptions | None = None
    ) -> KnowledgeBaseDocument:
        """Get a document: its status, and the error when it failed."""
        return self._request(
            "knowledge_bases.documents.get",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id, "doc_id": doc_id},
            request_options=request_options,
        )

    def delete(
        self, kb_id: str, doc_id: str, *, request_options: RequestOptions | None = None
    ) -> None:
        """Delete a document and its vectors."""
        self._request_empty(
            "knowledge_bases.documents.delete",
            path_params={"kb_id": kb_id, "doc_id": doc_id},
            request_options=request_options,
        )


class KnowledgeBasesResource(SyncAPIResource):
    """Your own text, web pages and files for agents to answer from."""

    documents: DocumentsResource

    def __init__(self, client: NexaVoxa) -> None:
        super().__init__(client)
        self.documents = DocumentsResource(client)

    def create(
        self,
        *,
        name: str,
        text: str | NotGiven | None = NOT_GIVEN,
        urls: Sequence[str] | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> KnowledgeBase:
        """Create a knowledge base from ``text``, ``urls`` or both.

        Its ``id`` is made from ``name``, so a name you used before adds to that one.
        """
        return self._request(
            "knowledge_bases.create",
            KnowledgeBase,
            body={"name": name, "text": text, "urls": urls},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> SyncPage[KnowledgeBase]:
        """List your knowledge bases, newest first."""
        return self._page(
            "knowledge_bases.list",
            KnowledgeBase,
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    def get(self, kb_id: str, *, request_options: RequestOptions | None = None) -> KnowledgeBase:
        """Get a knowledge base, with its document counts by status."""
        return self._request(
            "knowledge_bases.get",
            KnowledgeBase,
            path_params={"kb_id": kb_id},
            request_options=request_options,
        )

    def delete(self, kb_id: str, *, request_options: RequestOptions | None = None) -> None:
        """Delete a knowledge base and every document in it (409 ``in_use`` while an agent
        answers from it)."""
        self._request_empty(
            "knowledge_bases.delete",
            path_params={"kb_id": kb_id},
            request_options=request_options,
        )


# ---- async: generated by scripts/gen_async.py from the classes above; do not edit ----


class AsyncDocumentsResource(AsyncAPIResource):
    """A knowledge base's documents: text, web pages and uploaded files."""

    def list(
        self,
        kb_id: str,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[KnowledgeBaseDocument]:
        """List a knowledge base's documents, newest first."""
        return self._page(
            "knowledge_bases.documents.list",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id},
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    async def add(
        self,
        kb_id: str,
        *,
        text: str | NotGiven = NOT_GIVEN,
        url: str | NotGiven = NOT_GIVEN,
        title: str | NotGiven | None = NOT_GIVEN,
        doc_id: str | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> KnowledgeBaseDocument:
        """Add a document: ``text`` (indexed now, ``ready``) or a ``url`` (read and indexed
        in the background, ``pending``; the URL is the document's id). One of the two.
        """
        return await self._request(
            "knowledge_bases.documents.add",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id},
            body={"text": text, "url": url, "title": title, "doc_id": doc_id},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def upload(
        self,
        kb_id: str,
        file: FileInput,
        *,
        filename: str | None = None,
        content_type: str | None = None,
        title: str | NotGiven = NOT_GIVEN,
        doc_id: str | NotGiven = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> KnowledgeBaseDocument:
        """Upload a PDF, .txt or .md file (up to 10 MB) to index in the background.

        ``file`` is a path, the bytes, an open binary file, or a ``(filename, content)``
        or ``(filename, content, content_type)`` tuple. ``filename`` is needed with bytes;
        the content type is guessed from it unless you pass ``content_type``.
        """
        name, data, ctype = read_file(file, filename=filename, content_type=content_type)
        fields: dict[str, str] = {}
        if not isinstance(title, NotGiven):
            fields["title"] = title
        if not isinstance(doc_id, NotGiven):
            fields["doc_id"] = doc_id
        # Built once. With your own idempotency_key the boundary comes from it, so the
        # same upload sent again from anywhere is the same bytes.
        body, multipart_type = encode_multipart(
            fields=fields,
            file_field="file",
            filename=name,
            data=data,
            content_type=ctype,
            boundary_seed=idempotency_key,
        )
        return await self._request(
            "knowledge_bases.documents.upload",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id},
            content=body,
            content_type=multipart_type,
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    async def get(
        self, kb_id: str, doc_id: str, *, request_options: RequestOptions | None = None
    ) -> KnowledgeBaseDocument:
        """Get a document: its status, and the error when it failed."""
        return await self._request(
            "knowledge_bases.documents.get",
            KnowledgeBaseDocument,
            path_params={"kb_id": kb_id, "doc_id": doc_id},
            request_options=request_options,
        )

    async def delete(
        self, kb_id: str, doc_id: str, *, request_options: RequestOptions | None = None
    ) -> None:
        """Delete a document and its vectors."""
        await self._request_empty(
            "knowledge_bases.documents.delete",
            path_params={"kb_id": kb_id, "doc_id": doc_id},
            request_options=request_options,
        )


class AsyncKnowledgeBasesResource(AsyncAPIResource):
    """Your own text, web pages and files for agents to answer from."""

    documents: AsyncDocumentsResource

    def __init__(self, client: AsyncNexaVoxa) -> None:
        super().__init__(client)
        self.documents = AsyncDocumentsResource(client)

    async def create(
        self,
        *,
        name: str,
        text: str | NotGiven | None = NOT_GIVEN,
        urls: Sequence[str] | NotGiven | None = NOT_GIVEN,
        idempotency_key: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> KnowledgeBase:
        """Create a knowledge base from ``text``, ``urls`` or both.

        Its ``id`` is made from ``name``, so a name you used before adds to that one.
        """
        return await self._request(
            "knowledge_bases.create",
            KnowledgeBase,
            body={"name": name, "text": text, "urls": urls},
            idempotency_key=idempotency_key,
            request_options=request_options,
        )

    def list(
        self,
        *,
        limit: int | NotGiven = NOT_GIVEN,
        starting_after: str | NotGiven = NOT_GIVEN,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[KnowledgeBase]:
        """List your knowledge bases, newest first."""
        return self._page(
            "knowledge_bases.list",
            KnowledgeBase,
            query={"limit": limit, "starting_after": starting_after},
            request_options=request_options,
        )

    async def get(
        self, kb_id: str, *, request_options: RequestOptions | None = None
    ) -> KnowledgeBase:
        """Get a knowledge base, with its document counts by status."""
        return await self._request(
            "knowledge_bases.get",
            KnowledgeBase,
            path_params={"kb_id": kb_id},
            request_options=request_options,
        )

    async def delete(self, kb_id: str, *, request_options: RequestOptions | None = None) -> None:
        """Delete a knowledge base and every document in it (409 ``in_use`` while an agent
        answers from it)."""
        await self._request_empty(
            "knowledge_bases.delete",
            path_params={"kb_id": kb_id},
            request_options=request_options,
        )
