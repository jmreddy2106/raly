"""Section-aware overlapping text chunker for academic papers."""

from __future__ import annotations

import re
from dataclasses import dataclass

from pypdf import PdfReader  # noqa: F401  # keep dependency explicit

SECTION_PATTERN = re.compile(
    r"\b(abstract|introduction|related work|background|methodology|methods|"
    r"experiments|evaluation|results|discussion|conclusion|conclusions|references)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TextChunk:
    """A retrieval-ready chunk preserving page number and detected section."""

    chunk_index: int
    page_number: int
    section_name: str | None
    content: str
    token_count: int


def detect_section(text: str, current_section: str | None = None) -> str | None:
    """Detect common academic section headings near the start of a text block."""
    match = SECTION_PATTERN.search(text[:200])
    if match:
        return match.group(1).strip().title()
    return current_section


def chunk_pages(
    pages: list[object],
    *,
    chunk_words: int = 180,
    overlap_words: int = 30,
) -> list[TextChunk]:
    """
    Split extracted PageText objects into overlapping word-window chunks.

    Preserves 1-indexed `page_number` and tracks `section_name`.
    """
    if chunk_words <= 0:
        raise ValueError("chunk_words must be positive")
    if overlap_words < 0 or overlap_words >= chunk_words:
        raise ValueError("overlap_words must be >= 0 and < chunk_words")

    chunks: list[TextChunk] = []
    chunk_index = 0
    current_section: str | None = None
    step = chunk_words - overlap_words

    for page in pages:
        page_num = getattr(page, "page_number", 1)
        text = getattr(page, "text", "").strip()
        if not text:
            continue

        current_section = detect_section(text, current_section)
        words = text.split()
        if not words:
            continue

        start = 0
        while start < len(words):
            window = words[start : start + chunk_words]
            content = " ".join(window)
            chunks.append(
                TextChunk(
                    chunk_index=chunk_index,
                    page_number=page_num,
                    section_name=current_section,
                    content=content,
                    token_count=len(window),
                )
            )
            chunk_index += 1
            if start + chunk_words >= len(words):
                break
            start += step

    return chunks
