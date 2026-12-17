"""Structure and organization assessment module (15% suggested weight)."""

from __future__ import annotations

import re

from services.review_engine.evidence.models import (
    DimensionAssessment,
    Finding,
    extract_snippet,
)

EXPECTED_SECTIONS = [
    ("abstract", re.compile(r"\babstract\b", re.IGNORECASE)),
    ("introduction", re.compile(r"\bintroduction\b", re.IGNORECASE)),
    ("related_work", re.compile(r"\b(related work|literature review|literature survey|literature|background)\b", re.IGNORECASE)),
    ("methodology", re.compile(r"\b(methodology|methods|materials and methods|proposed method|approach|architecture)\b", re.IGNORECASE)),
    ("results", re.compile(r"\b(results and discussions?|results|experiments|evaluation|experimental setup)\b", re.IGNORECASE)),
    ("conclusion", re.compile(r"\b(conclusion|conclusions|future work)\b", re.IGNORECASE)),
    ("references", re.compile(r"\b(references|bibliography|works cited)\b", re.IGNORECASE)),
]

HEADING_SECTIONS = [
    ("abstract", re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:\d+\.?\s*)?abstract\b", re.IGNORECASE)),
    ("introduction", re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:(?:I|1)\.?\s*)?introduction\b", re.IGNORECASE)),
    ("related_work", re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:(?:II|2)\.?\s*)?(?:related work|literature review|literature survey|literature|background)\b", re.IGNORECASE)),
    ("methodology", re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:(?:III|3|2)\.?\s*)?(?:methodology|methods|materials and methods|proposed method|approach)\b", re.IGNORECASE)),
    ("results", re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:(?:IV|V|4|5)\.?\s*)?(?:results and discussions?|results|experiments|evaluation|experimental setup)\b", re.IGNORECASE)),
    ("conclusion", re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:(?:V|VI|5|6)\.?\s*)?(?:conclusion|conclusions)\b", re.IGNORECASE)),
    ("references", re.compile(r"(?:^|\n)\s*(?:#+\s*)?(?:references|bibliography|works cited)\b", re.IGNORECASE)),
]


def assess(text: str) -> dict:
    """Return an evidence-backed assessment for manuscript structure and organization."""
    cleaned = text.strip()
    if len(cleaned) < 40:
        return DimensionAssessment(
            dimension="structure",
            score=20.0,
            summary="Manuscript text is too short to verify section organization.",
            confidence=0.2,
            findings=[
                Finding(
                    dimension="structure",
                    severity="high",
                    location="Full manuscript",
                    evidence=extract_snippet(cleaned, 0, 100),
                    recommendation="Provide full manuscript text with section headings.",
                    confidence=0.9,
                )
            ],
            weaknesses=["Unable to detect standard academic sections."],
        ).model_dump()

    found_positions: dict[str, int] = {}
    heading_positions: dict[str, int] = {}
    missing_sections: list[str] = []

    heading_map = dict(HEADING_SECTIONS)
    for name, pattern in EXPECTED_SECTIONS:
        h_match = heading_map[name].search(cleaned)
        if h_match:
            found_positions[name] = h_match.start()
            heading_positions[name] = h_match.start()
        else:
            match = pattern.search(cleaned)
            if match:
                found_positions[name] = match.start()
            else:
                missing_sections.append(name)

    coverage_ratio = len(found_positions) / len(EXPECTED_SECTIONS)
    score = 30.0 + coverage_ratio * 65.0

    # Verify logical ordering using detected section headings (avoids false positives from body mentions)
    ordered_keys = [name for name, _ in EXPECTED_SECTIONS if name in found_positions]
    heading_ordered = [name for name, _ in EXPECTED_SECTIONS if name in heading_positions]
    positions_in_order = [heading_positions[k] for k in heading_ordered]
    in_order = positions_in_order == sorted(positions_in_order)
    if in_order and len(found_positions) >= 4:
        score += 5.0
    elif not in_order:
        score -= 8.0

    findings: list[Finding] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    if found_positions:
        strengths.append(f"Detected {len(found_positions)}/{len(EXPECTED_SECTIONS)} core academic sections.")
    if missing_sections:
        findings.append(
            Finding(
                dimension="structure",
                severity="medium" if len(missing_sections) >= 3 else "low",
                location="Document outline",
                evidence=f"Detected sections: {', '.join(ordered_keys) or 'none'}; missing: {', '.join(missing_sections)}.",
                recommendation=f"Add or clearly label missing section(s): {', '.join(missing_sections)}.",
                confidence=0.82,
            )
        )
        weaknesses.append(f"Missing explicit section headings for: {', '.join(missing_sections)}.")

    if not in_order:
        findings.append(
            Finding(
                dimension="structure",
                severity="medium",
                location="Section ordering",
                evidence=f"Section appearance order: {ordered_keys}",
                recommendation="Reorganize sections to follow standard flow: Abstract -> Introduction -> Related Work -> Methodology -> Results -> Conclusion -> References.",
                confidence=0.75,
            )
        )
        weaknesses.append("Section order deviates from standard IMRaD academic flow.")

    if not findings:
        findings.append(
            Finding(
                dimension="structure",
                severity="info",
                location="Document outline",
                evidence=extract_snippet(cleaned, 0, 150),
                recommendation="All core structural sections are present and logically ordered.",
                confidence=0.85,
            )
        )

    score = round(max(0.0, min(100.0, score)), 2)
    confidence = round(min(0.92, 0.6 + coverage_ratio * 0.3), 2)

    return DimensionAssessment(
        dimension="structure",
        score=score,
        summary=f"Found {len(found_positions)} of {len(EXPECTED_SECTIONS)} expected academic sections.",
        confidence=confidence,
        findings=findings,
        strengths=strengths,
        weaknesses=weaknesses,
        metrics={
            "found_sections": ordered_keys,
            "missing_sections": missing_sections,
            "logical_order": in_order,
        },
    ).model_dump()
