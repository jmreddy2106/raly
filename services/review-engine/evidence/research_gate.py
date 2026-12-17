"""Validates that an uploaded document is a research paper before running review scoring."""

from __future__ import annotations

import re

RESEARCH_SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("abstract", re.compile(r"\babstract\b", re.IGNORECASE)),
    ("introduction", re.compile(r"\bintroduction\b", re.IGNORECASE)),
    ("related_work", re.compile(r"\b(related work|literature review|background)\b", re.IGNORECASE)),
    ("methodology", re.compile(r"\b(methodology|methods|proposed method|approach|architecture)\b", re.IGNORECASE)),
    ("results", re.compile(r"\b(results|experiments|evaluation|experimental setup)\b", re.IGNORECASE)),
    ("conclusion", re.compile(r"\b(conclusion|conclusions|future work)\b", re.IGNORECASE)),
    ("references", re.compile(r"\b(references|bibliography)\b", re.IGNORECASE)),
    ("citations", re.compile(r"(\[\s*\d+\s*\]|\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,?\s*(?:19|20)\d{2}\))")),
]


CORE_ACADEMIC_SIGNALS = {"abstract", "introduction", "related_work", "methodology", "references"}


def is_research_paper(text: str, *, min_signals: int = 2) -> tuple[bool, list[str], str]:
    """
    Check whether extracted manuscript text has academic paper structure.

    Returns (is_valid, detected_signals, reason).
    """
    cleaned = text.strip()
    if not cleaned:
        return True, [], "Empty or image-only document."

    detected = [name for name, pat in RESEARCH_SECTION_PATTERNS if pat.search(cleaned)]
    has_core_anchor = any(sig in CORE_ACADEMIC_SIGNALS for sig in detected)
    if len(detected) >= min_signals and has_core_anchor:
        return True, detected, "Valid research paper structure detected."

    return (
        False,
        detected,
        "Uploaded document does not appear to be a research paper "
        "(missing academic sections such as Abstract, Introduction, Methodology, Results, or References).",
    )
