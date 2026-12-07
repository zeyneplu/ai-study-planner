"""Turn uploaded course files (.txt, .md, .pdf) into plain text."""

from __future__ import annotations

import io
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePath

SUPPORTED_EXTENSIONS = (".txt", ".md", ".pdf")


class UnsupportedFileTypeError(ValueError):
    """The file extension is not one we can read."""


class EmptyDocumentError(ValueError):
    """The file was readable but contained no text (e.g. a scanned PDF)."""


@dataclass(frozen=True)
class Document:
    name: str
    text: str


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")  # never fails; good enough for Western-encoded notes


def _pdf_text(name: str, data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)
    except Exception as exc:  # pypdf raises many types on odd files (e.g. DependencyError for AES)
        raise ValueError(f"Could not read PDF {name!r}: {exc}") from exc


def extract_text(filename: str, data: bytes) -> str:
    """Return the plain text of one uploaded file, chosen by its extension."""
    ext = PurePath(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileTypeError(
            f"Unsupported file type {ext or '(none)'!r} for {filename!r}; "
            f"supported: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
    text = _pdf_text(filename, data) if ext == ".pdf" else _decode(data)
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise EmptyDocumentError(f"No text found in {filename!r}")
    return text


def ingest_files(files: Iterable[tuple[str, bytes]]) -> list[Document]:
    """Extract text from (filename, bytes) pairs, preserving order."""
    return [Document(name=name, text=extract_text(name, data)) for name, data in files]
