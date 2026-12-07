from __future__ import annotations

import os
from collections.abc import Mapping
from typing import IO, Any, Literal, TypedDict, TypeVar, Union, final

import httpx

__all__ = [
    "NOT_GIVEN",
    "FileContent",
    "FileInput",
    "NotGiven",
    "RequestOptions",
]

_T = TypeVar("_T")


@final
class NotGiven:
    """The default of every optional request field: "leave it out of the request".

    Different from ``None``, which sends JSON ``null``. That matters on updates, where
    ``null`` is a value: ``client.agents.update(42, welcome_message=None)`` turns the
    greeting off, while leaving ``welcome_message`` out keeps it.
    """

    _instance: NotGiven | None = None

    def __new__(cls) -> NotGiven:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> Literal[False]:
        return False

    def __repr__(self) -> str:
        return "NOT_GIVEN"

    def __reduce__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = NotGiven()

NotGivenOr = Union[_T, NotGiven]  # noqa: UP007 (a runtime alias, must work on 3.10)


class RequestOptions(TypedDict, total=False):
    """Per-request settings, passed as ``request_options={...}`` to any method.

    Keys:
        timeout: Seconds (or an :class:`httpx.Timeout`) for this request only.
        max_retries: Retries for this request only.
        extra_headers: Headers to add to (or override on) this request.
        extra_query: Query parameters to add to this request.
        extra_body: JSON fields to add to this request's body, for a field the API has
            and this library does not know yet.
    """

    timeout: float | httpx.Timeout | None
    max_retries: int
    extra_headers: Mapping[str, str]
    extra_query: Mapping[str, Any]
    extra_body: Mapping[str, Any]


#: What an upload accepts: a path (``str`` or ``Path``), the bytes, or an open binary file.
FileContent = Union[str, os.PathLike[str], bytes, bytearray, memoryview, IO[bytes]]  # noqa: UP007
#: A file, or ``(filename, file)``, or ``(filename, file, content_type)``.
FileInput = Union[  # noqa: UP007
    FileContent,
    tuple[str, FileContent],
    tuple[str, FileContent, str],
]
