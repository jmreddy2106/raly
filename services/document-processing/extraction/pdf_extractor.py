"""Page-aware PDF text extraction using pypdf."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass(frozen=True)
class PageText:
    """Extracted text for a single PDF page (1-indexed)."""

    page_number: int
    text: str


def extract_pages_from_pdf(pdf_path: str | Path) -> list[PageText]:
    """
    Validate and extract page-by-page text from a local PDF file.

    Raises ValueError if the file does not exist or is not a valid PDF.
    """
    path = Path(pdf_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"PDF file not found: {path}")

    with path.open("rb") as fh:
        header = fh.read(5)
    if header != b"%PDF-":
        raise ValueError(f"Invalid PDF header in file: {path}")

    reader = PdfReader(str(path))
    pages: list[PageText] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw_text = (page.extract_text() or "").replace("\x00", "")
        cleaned = " ".join(raw_text.split())
        if cleaned:
            pages.append(PageText(page_number=idx, text=cleaned))
    return pages
