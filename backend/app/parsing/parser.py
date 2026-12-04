"""Text extraction from uploaded CVs and job descriptions (PDF, DOCX, TXT/MD).

Every failure is turned into a ParseError with an HTTP status and a message the
user can act on, so a bad file never becomes a 500.
"""

from __future__ import annotations

import io
import logging
import re
from pathlib import Path

log = logging.getLogger("skillbridge.parsing")

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MIN_PDF_CHARS = 50  # less than this from a PDF almost always means a scanned image

UNSUPPORTED_MESSAGE = "Please upload a PDF, DOCX or TXT file."
SCANNED_PDF_MESSAGE = (
    "We couldn't read text from this PDF. It may be a scanned image; please paste the text instead."
)


class ParseError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def extension_of(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def parse_file(filename: str, content: bytes) -> str:
    """Return cleaned text from a file's bytes, or raise ParseError (415 / 422)."""
    ext = extension_of(filename)
    if ext not in SUPPORTED_EXTENSIONS:
        raise ParseError(415, UNSUPPORTED_MESSAGE)
    if not content:
        raise ParseError(422, "The file is empty.")

    if ext == ".pdf":
        text = _pdf_text(content)
    elif ext == ".docx":
        text = _docx_text(content)
    else:
        text = content.decode("utf-8", errors="replace").lstrip("﻿")

    text = clean_text(text)
    if ext == ".pdf" and len(text) < MIN_PDF_CHARS:
        raise ParseError(422, SCANNED_PDF_MESSAGE)
    if not text:
        raise ParseError(422, "The file doesn't contain any text.")
    return text


def _pdf_text(content: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as e:  # noqa: BLE001
                raise ParseError(422, "This PDF is password-protected. Please paste the text instead.") from e
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except ParseError:
        raise
    except Exception as e:  # noqa: BLE001 - any pypdf failure means an unreadable file
        log.info("PDF parse failed: %s", e)
        raise ParseError(422, "This PDF looks damaged and can't be read. Please paste the text instead.") from e


def _docx_text(content: bytes) -> str:
    from docx import Document

    try:
        doc = Document(io.BytesIO(content))
    except Exception as e:  # noqa: BLE001 - not a valid .docx (zip) file
        log.info("DOCX parse failed: %s", e)
        raise ParseError(422, "This DOCX file looks damaged and can't be read. Please paste the text instead.") from e

    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:  # many CV templates put skills or dates in tables
        for row in table.rows:
            cells = list(dict.fromkeys(c.text.strip() for c in row.cells if c.text.strip()))
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


_SENTENCE_END = (".", ":", ";", "!", "?")
_BULLET = re.compile(r"^\s*([-*•▪●◦–]|\d+[.)])\s")


def clean_text(text: str) -> str:
    """Normalise whitespace and join lines that a PDF wrapped in the middle of a sentence."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    lines = [re.sub(r"[ \t\f\v]+", " ", line).strip() for line in text.split("\n")]

    out: list[str] = []
    for line in lines:
        prev = out[-1] if out else ""
        wrapped = (
            prev
            and line
            and line[0].islower()
            and not prev.endswith(_SENTENCE_END)
            and not _BULLET.match(line)
        )
        if wrapped:
            out[-1] = f"{prev} {line}"
        else:
            out.append(line)

    joined = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()
