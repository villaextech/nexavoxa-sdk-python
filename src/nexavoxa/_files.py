"""Building a file upload.

The multipart body is built once, as bytes, before the first attempt. Two reasons:

- The API's ``Idempotency-Key`` check compares request bodies byte for byte. A retry
  with a fresh random multipart boundary would be refused as ``idempotency_key_reused``.
  When the caller passes their own key, the boundary is derived from it, so the same
  upload sent again from another process (with the same key) is byte-identical too.
- The upload route requires a ``Content-Length`` (411 without one), which a body of
  known bytes always has.
"""

from __future__ import annotations

import hashlib
import mimetypes
import os
import secrets
from collections.abc import Mapping
from pathlib import Path, PurePath
from typing import Any, cast

from ._types import FileContent, FileInput

# Types the upload route accepts, for names ``mimetypes`` does not know on every OS.
_KNOWN_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
}


def guess_content_type(filename: str) -> str:
    suffix = PurePath(filename).suffix.lower()
    if suffix in _KNOWN_TYPES:
        return _KNOWN_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(filename)
    return guessed or "application/octet-stream"


def _read(content: FileContent) -> tuple[bytes, str | None]:
    """The bytes, and the file name when the content has one (a path or a named file)."""
    if isinstance(content, (bytes, bytearray, memoryview)):
        return bytes(content), None
    if isinstance(content, (str, os.PathLike)):
        path = Path(content)
        return path.read_bytes(), path.name
    stream: Any = content
    if hasattr(stream, "read"):
        data: object = stream.read()
        if isinstance(data, str):
            msg = "Open the file in binary mode ('rb'): text-mode files can't be uploaded as-is."
            raise TypeError(msg)
        if not isinstance(data, (bytes, bytearray, memoryview)):
            msg = f"The file's read() returned a {type(data).__name__}, not bytes."
            raise TypeError(msg)
        name = getattr(stream, "name", None)
        return bytes(cast("bytes", data)), os.path.basename(name) if isinstance(name, str) else None
    msg = f"Can't upload a {type(content).__name__}: pass a path, bytes or a binary file."
    raise TypeError(msg)


def read_file(
    file: FileInput, *, filename: str | None, content_type: str | None
) -> tuple[str, bytes, str]:
    """``(filename, bytes, content_type)`` for any accepted way of passing a file."""
    if isinstance(file, tuple):
        if len(file) == 3:
            name, content, ctype = file
        else:
            name, content = file
            ctype = None
        data, _ = _read(content)
        filename = filename or name
        content_type = content_type or ctype
    else:
        data, own_name = _read(file)
        filename = filename or own_name
    if not filename:
        msg = (
            "Pass filename= with bytes (e.g. filename='notes.txt'): the API tells a PDF from "
            "text by the file's name and content."
        )
        raise ValueError(msg)
    return filename, data, content_type or guess_content_type(filename)


def _quote(value: str) -> str:
    # The escaping browsers and httpx use for a name in Content-Disposition.
    return value.replace("\\", "\\\\").replace('"', "%22").replace("\r", "%0D").replace("\n", "%0A")


def _boundary(seed: str | None, attempt: int) -> str:
    if seed is None:
        return secrets.token_hex(16)
    material = f"nexavoxa-multipart:{attempt}:{seed}".encode("utf-8", "surrogatepass")
    return "nexavoxa-" + hashlib.sha256(material).hexdigest()[:32]


def _choose_boundary(seed: str | None, contents: list[bytes]) -> str:
    """A boundary that appears in none of ``contents``: derived from ``seed`` (the
    caller's Idempotency-Key) so that it is the same in every process, else random."""
    attempt = 0
    while True:
        boundary = _boundary(seed, attempt)
        marker = f"--{boundary}".encode("ascii")
        if not any(marker in content for content in contents):
            return boundary
        attempt += 1


def encode_multipart(
    *,
    fields: Mapping[str, str],
    file_field: str,
    filename: str,
    data: bytes,
    content_type: str,
    boundary: str | None = None,
    boundary_seed: str | None = None,
) -> tuple[bytes, str]:
    """``(body, content_type_header)`` of a multipart/form-data body.

    ``boundary_seed``: the caller's Idempotency-Key, to derive the boundary from. Without
    one (the library made the key) the boundary is random.
    """
    if boundary is None:
        contents = [data, *(value.encode("utf-8") for value in fields.values())]
        boundary = _choose_boundary(boundary_seed, contents)
    marker = f"--{boundary}".encode("ascii")
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(marker)
        parts.append(f'Content-Disposition: form-data; name="{_quote(name)}"'.encode())
        parts.append(b"")
        parts.append(value.encode("utf-8"))
    parts.append(marker)
    parts.append(
        (
            f'Content-Disposition: form-data; name="{_quote(file_field)}"; '
            f'filename="{_quote(filename)}"'
        ).encode()
    )
    parts.append(f"Content-Type: {content_type}".encode())
    parts.append(b"")
    parts.append(data)
    parts.append(f"--{boundary}--".encode("ascii"))
    parts.append(b"")
    body = b"\r\n".join(parts)
    return body, f"multipart/form-data; boundary={boundary}"
