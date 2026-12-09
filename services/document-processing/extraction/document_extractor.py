"""Multi-format document text extraction with virtual 450-word pagination."""

from __future__ import annotations

import html
import importlib.util
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS: set[str] = {
    ".pdf",
    ".md",
    ".txt",
    ".doc",
    ".docx",
    ".rtf",
    ".tex",
    ".html",
    ".htm",
}

VIRTUAL_PAGE_WORDS = 450

_RTF_SKIP_DESTINATIONS = (
    "fonttbl",
    "colortbl",
    "stylesheet",
    "info",
    "pict",
    "object",
    "header",
    "footer",
    "footnote",
    "fldinst",
)


def _load_pdf_extractor() -> Any:
    module_name = "raly_pdf_extractor"
    if module_name in sys.modules:
        return sys.modules[module_name]
    pdf_extractor_path = Path(__file__).resolve().parent / "pdf_extractor.py"
    spec = importlib.util.spec_from_file_location(module_name, pdf_extractor_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load pdf_extractor from {pdf_extractor_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_pdf_extractor = _load_pdf_extractor()
PageText = _pdf_extractor.PageText
extract_pages_from_pdf = _pdf_extractor.extract_pages_from_pdf


def _split_into_virtual_pages(
    text: str,
    *,
    words_per_page: int = VIRTUAL_PAGE_WORDS,
) -> list[PageText]:
    """Split extracted text into ~450-word virtual pages for consistent SaaS metering."""
    words = text.split()
    if not words:
        return []
    pages: list[PageText] = []
    for idx, start in enumerate(range(0, len(words), words_per_page), start=1):
        chunk = " ".join(words[start : start + words_per_page])
        pages.append(PageText(page_number=idx, text=chunk))
    return pages


def _extract_docx_text(path: Path) -> str:
    """Extract paragraph text from word/document.xml inside a .docx zip archive."""
    try:
        with zipfile.ZipFile(path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError(f"Invalid DOCX archive (missing word/document.xml): {path}")
            xml_bytes = zf.read("word/document.xml")
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Invalid DOCX file: {path}") from exc

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ValueError(f"Corrupt XML in DOCX file: {path}") from exc

    paragraphs: list[str] = []
    for elem in root.iter():
        if elem.tag == "p" or elem.tag.endswith("}p"):
            para_text = "".join(elem.itertext()).strip()
            if para_text:
                paragraphs.append(para_text)
    return "\n\n".join(paragraphs)


def _strip_rtf_groups(raw_rtf: str) -> str:
    """Remove RTF metadata groups such as fonttbl/colortbl/stylesheet and \\* destinations."""
    out: list[str] = []
    skip_depth: int | None = None
    depth = 0
    i = 0
    n = len(raw_rtf)
    skip_pattern = re.compile(r"\\(?:\*|(?:" + "|".join(_RTF_SKIP_DESTINATIONS) + r"))\b")

    while i < n:
        ch = raw_rtf[i]
        if ch == "{" and (i == 0 or raw_rtf[i - 1] != "\\"):
            depth += 1
            if skip_depth is None:
                lookahead = raw_rtf[i + 1 : i + 32]
                if skip_pattern.match(lookahead):
                    skip_depth = depth
            i += 1
            continue
        if ch == "}" and (i == 0 or raw_rtf[i - 1] != "\\"):
            if skip_depth == depth:
                skip_depth = None
            depth = max(0, depth - 1)
            i += 1
            continue
        if skip_depth is None:
            out.append(ch)
        i += 1
    return "".join(out)


def _extract_rtf_text(path: Path) -> str:
    """Strip RTF control words and groups to extract readable text."""
    raw = path.read_bytes().decode("latin-1", errors="replace")
    stripped = _strip_rtf_groups(raw)

    # Decode RTF hex escapes (\'hh) and unicode escapes (\uN?)
    stripped = re.sub(
        r"\\'([0-9a-fA-F]{2})",
        lambda m: bytes.fromhex(m.group(1)).decode("cp1252", errors="replace"),
        stripped,
    )
    stripped = re.sub(
        r"\\u(-?\d+)\??",
        lambda m: chr(int(m.group(1)) & 0xFFFF),
        stripped,
    )
    stripped = re.sub(r"\\(?:par|line)\b\s?", "\n", stripped)
    stripped = re.sub(r"\\tab\b\s?", " ", stripped)
    # Remove remaining control words and escaped symbols
    stripped = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", stripped)
    stripped = re.sub(r"\\[^a-zA-Z\s]", "", stripped)
    stripped = stripped.replace("{", "").replace("}", "")
    return " ".join(stripped.split())


def _extract_doc_text(path: Path) -> str:
    """Extract readable text from binary .doc using system tools or printable-run fallback."""
    if shutil.which("textutil"):
        try:
            proc = subprocess.run(
                ["textutil", "-convert", "txt", "-stdout", str(path)],
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
            )
            if proc.stdout.strip():
                return proc.stdout
        except (subprocess.SubprocessError, OSError):
            pass

    if shutil.which("antiword"):
        try:
            proc = subprocess.run(
                ["antiword", str(path)],
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
            )
            if proc.stdout.strip():
                return proc.stdout
        except (subprocess.SubprocessError, OSError):
            pass

    raw = path.read_bytes()
    utf16_runs = [
        chunk.decode("utf-16-le", errors="ignore")
        for chunk in re.findall(rb"(?:[\x20-\x7e]\x00){4,}", raw)
    ]
    ascii_runs = [
        chunk.decode("utf-8", errors="replace")
        for chunk in re.findall(rb"[\x20-\x7e\r\n\t]{4,}", raw)
    ]
    combined = " ".join(utf16_runs if utf16_runs else ascii_runs)
    return " ".join(combined.split())


def _extract_plain_or_markup_text(path: Path, suffix: str) -> str:
    """Decode UTF-8 text and strip HTML tags when reading .html/.htm files."""
    text = path.read_bytes().decode("utf-8", errors="replace")
    if suffix in {".html", ".htm"}:
        text = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1>", " ", text)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html.unescape(text)
    return text


def extract_pages_from_file(file_path: str | Path) -> list[PageText]:
    """
    Extract page-aware text from any supported document format.

    Raises ValueError for unsupported extensions or empty/unreadable files.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported document extension: {suffix or '(none)'}")

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Document file not found: {path}")

    if suffix == ".pdf":
        return extract_pages_from_pdf(path)

    if suffix == ".docx":
        raw_text = _extract_docx_text(path)
    elif suffix == ".rtf":
        raw_text = _extract_rtf_text(path)
    elif suffix == ".doc":
        raw_text = _extract_doc_text(path)
    else:
        raw_text = _extract_plain_or_markup_text(path, suffix)

    pages = _split_into_virtual_pages(raw_text)
    if not pages:
        raise ValueError(f"Document contains no readable text: {path}")
    return pages
