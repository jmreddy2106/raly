"""Page-aware PDF text extraction using pypdf with image-only PDF rejection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pypdf import PdfReader

MIN_SELECTABLE_TEXT_CHARS = 40


@dataclass(frozen=True)
class PageText:
    """Extracted text for a single PDF page (1-indexed)."""

    page_number: int
    text: str


def _page_has_embedded_image(page: Any) -> bool:
    """Return True when a PDF page contains at least one embedded image XObject."""
    try:
        if len(getattr(page, "images", None) or ()) > 0:
            return True
    except Exception:
        pass
    try:
        resources = page.get("/Resources")
        if resources:
            xobjects = resources.get("/XObject")
            if hasattr(xobjects, "get_object"):
                xobjects = xobjects.get_object()
            if isinstance(xobjects, dict):
                for obj in xobjects.values():
                    resolved = obj.get_object() if hasattr(obj, "get_object") else obj
                    if hasattr(resolved, "get") and resolved.get("/Subtype") == "/Image":
                        return True
    except Exception:
        pass
    return False


def extract_pages_from_pdf(pdf_path: str | Path) -> list[PageText]:
    """
    Validate and extract page-by-page text from a local PDF file.

    Rejects image-only / scanned PDFs that embed images without selectable text.
    Raises ValueError if the file is not a valid PDF or is image-based without text.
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
    has_embedded_images = False

    for idx, page in enumerate(reader.pages, start=1):
        if not has_embedded_images and _page_has_embedded_image(page):
            has_embedded_images = True
        raw_text = (page.extract_text() or "").replace("\x00", "")
        cleaned = " ".join(raw_text.split())
        if cleaned:
            pages.append(PageText(page_number=idx, text=cleaned))

    total_text_chars = sum(len(p.text) for p in pages)
    if has_embedded_images and total_text_chars < MIN_SELECTABLE_TEXT_CHARS:
        raise ValueError(
            "Uploaded PDF contains embedded or scanned images without selectable text. "
            "Image-only PDFs are not supported—please upload a text-selectable PDF or another supported format."
        )

    return pages
