"""Citation quality and reference integrity assessment module (15% suggested weight)."""

from __future__ import annotations

import re

from services.review_engine.evidence.models import (
    DimensionAssessment,
    Finding,
    extract_snippet,
)

NUMERIC_CITATION_PATTERN = re.compile(r"\[\s*\d+(?:\s*[-,]\s*\d+)*\s*\]")
AUTHOR_YEAR_PATTERN = re.compile(r"\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,?\s*(?:19|20)\d{2}[a-z]?\)")
DOI_OR_ARXIV_PATTERN = re.compile(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+|arXiv:\d{4}\.\d{4,5})", re.IGNORECASE)
YEAR_PATTERN = re.compile(r"\b(202[0-6]|201\d)\b")


def assess(text: str) -> dict:
    """Return an evidence-backed assessment for citation quality and reference integrity."""
    cleaned = text.strip()
    if len(cleaned) < 40:
        return DimensionAssessment(
            dimension="citations",
            score=15.0,
            summary="Insufficient text to evaluate citations and references.",
            confidence=0.2,
            findings=[
                Finding(
                    dimension="citations",
                    severity="high",
                    location="References",
                    evidence=extract_snippet(cleaned, 0, 100),
                    recommendation="Include full manuscript text with in-text citations and bibliography.",
                    confidence=0.9,
                )
            ],
            weaknesses=["No citations or references available for inspection."],
        ).model_dump()

    numeric_cites = NUMERIC_CITATION_PATTERN.findall(cleaned)
    author_year_cites = AUTHOR_YEAR_PATTERN.findall(cleaned)
    total_intext = len(numeric_cites) + len(author_year_cites)
    has_ref_section = bool(re.search(r"\b(references|bibliography)\b", cleaned, re.IGNORECASE))
    identifiers = DOI_OR_ARXIV_PATTERN.findall(cleaned)
    recent_years = [int(y) for y in YEAR_PATTERN.findall(cleaned) if int(y) >= 2022]

    score = 35.0
    findings: list[Finding] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    if total_intext >= 8:
        score += 30.0
        strengths.append(f"Strong in-text citation density ({total_intext} citation markers detected).")
    elif total_intext >= 3:
        score += 18.0
        strengths.append(f"Moderate in-text citation presence ({total_intext} markers).")
    else:
        findings.append(
            Finding(
                dimension="citations",
                severity="high",
                location="Body text",
                evidence=extract_snippet(cleaned, 0, 150),
                recommendation="Support empirical and background claims with explicit in-text citations (e.g. [1] or (Author, 2024)).",
                confidence=0.85,
            )
        )
        weaknesses.append("Low in-text citation density.")

    if has_ref_section:
        score += 20.0
        strengths.append("Dedicated References/Bibliography section present.")
    else:
        findings.append(
            Finding(
                dimension="citations",
                severity="high",
                location="End of manuscript",
                evidence="No 'References' or 'Bibliography' heading detected.",
                recommendation="Include a complete, formatted References section at the end of the manuscript.",
                confidence=0.88,
            )
        )
        weaknesses.append("Missing dedicated References section.")

    if identifiers:
        score += 10.0
        strengths.append(f"Includes persistent identifiers (DOIs/arXiv IDs: {len(identifiers)} found).")
    else:
        findings.append(
            Finding(
                dimension="citations",
                severity="low",
                location="References section",
                evidence="No DOI or arXiv identifiers found in reference entries.",
                recommendation="Add DOIs or arXiv IDs to reference entries to improve reference integrity and verifiability.",
                confidence=0.75,
            )
        )

    if recent_years:
        score += 5.0
        strengths.append(f"Cites recent literature (2022–2026: {len(recent_years)} year mentions).")
    else:
        findings.append(
            Finding(
                dimension="citations",
                severity="low",
                location="Literature coverage",
                evidence="No recent (2022–2026) publication years detected in citations.",
                recommendation="Ensure related work covers recent state-of-the-art studies (2022–2026).",
                confidence=0.7,
            )
        )

    if not findings:
        findings.append(
            Finding(
                dimension="citations",
                severity="info",
                location="References",
                evidence=f"Found {total_intext} in-text citations and {len(identifiers)} DOI/arXiv identifiers.",
                recommendation="Verify 1-to-1 correspondence between all in-text citations and bibliography entries.",
                confidence=0.8,
            )
        )

    score = round(max(0.0, min(100.0, score)), 2)
    confidence = round(0.82 if has_ref_section else 0.65, 2)

    return DimensionAssessment(
        dimension="citations",
        score=score,
        summary=f"Detected {total_intext} in-text citations, {len(identifiers)} DOI/arXiv IDs, references_section={has_ref_section}.",
        confidence=confidence,
        findings=findings,
        strengths=strengths,
        weaknesses=weaknesses,
        metrics={
            "intext_citation_count": total_intext,
            "has_references_section": has_ref_section,
            "persistent_identifier_count": len(identifiers),
            "recent_year_mentions": len(recent_years),
        },
    ).model_dump()
