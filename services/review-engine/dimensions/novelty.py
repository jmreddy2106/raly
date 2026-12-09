"""Evidence-based novelty and research contribution assessment module (25% suggested weight)."""

from __future__ import annotations

import re
from typing import Any

from services.review_engine.evidence.models import (
    DimensionAssessment,
    Finding,
    extract_snippet,
)

CONTRIBUTION_PATTERN = re.compile(
    r"\b(we propose|we introduce|novel|our contribution|first to|unlike prior|outperforms)\b",
    re.IGNORECASE,
)
PRIOR_WORK_PATTERN = re.compile(
    r"\b(prior work|previous studies|related work|existing methods|state-of-the-art|literature)\b",
    re.IGNORECASE,
)


def assess(text: str, *, similarity_matches: list[dict[str, Any]] | None = None) -> dict:
    """
    Return an evidence-backed assessment for novelty and contribution.

    Enforces Raly policy: do not claim novelty is established without sufficient
    prior-work coverage, and never treat textual similarity as proof of plagiarism.
    """
    cleaned = text.strip()
    if len(cleaned) < 40:
        return DimensionAssessment(
            dimension="novelty",
            score=15.0,
            summary="Insufficient text to assess research novelty.",
            confidence=0.2,
            findings=[
                Finding(
                    dimension="novelty",
                    severity="high",
                    location="Introduction / Related Work",
                    evidence=extract_snippet(cleaned, 0, 100),
                    recommendation="Provide clear contribution statements and prior-work comparisons.",
                    confidence=0.9,
                )
            ],
            weaknesses=["Insufficient text for novelty evaluation."],
        ).model_dump()

    contrib_matches = list(CONTRIBUTION_PATTERN.finditer(cleaned))
    prior_matches = list(PRIOR_WORK_PATTERN.finditer(cleaned))
    sim_list = similarity_matches or []
    max_sim = max((float(m.get("score", 0.0)) for m in sim_list), default=0.0)

    score = 40.0
    findings: list[Finding] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    if contrib_matches:
        score += 25.0
        m = contrib_matches[0]
        strengths.append("Explicitly articulates research contributions.")
    else:
        findings.append(
            Finding(
                dimension="novelty",
                severity="high",
                location="Abstract / Introduction",
                evidence=extract_snippet(cleaned, 0, 150),
                recommendation="State concrete, falsifiable research contributions explicitly in the Abstract and Introduction.",
                confidence=0.82,
            )
        )
        weaknesses.append("Contribution statements are implicit or unclear.")

    # Policy: Do not claim novelty is established without sufficient prior-work coverage.
    if len(prior_matches) >= 2:
        score += 25.0
        strengths.append("Contextualizes contributions against prior work and existing methods.")
    elif len(prior_matches) == 1:
        score += 12.0
        findings.append(
            Finding(
                dimension="novelty",
                severity="medium",
                location="Related Work",
                evidence=extract_snippet(cleaned, max(0, prior_matches[0].start() - 20), 140),
                recommendation="Expand prior-work comparison to clearly differentiate your approach from recent literature.",
                confidence=0.75,
            )
        )
        weaknesses.append("Limited prior-work coverage; novelty cannot be fully established.")
    else:
        findings.append(
            Finding(
                dimension="novelty",
                severity="high",
                location="Related Work",
                evidence="No explicit prior-work comparison markers found.",
                recommendation="Add a dedicated Related Work comparison; novelty cannot be established without sufficient prior-work coverage.",
                confidence=0.88,
            )
        )
        weaknesses.append("Missing prior-work coverage required to establish novelty.")

    if sim_list:
        if max_sim >= 0.85:
            score -= 10.0
            findings.append(
                Finding(
                    dimension="novelty",
                    severity="medium",
                    location="Corpus similarity check",
                    evidence=f"High semantic similarity (score={max_sim:.2f}) with existing corpus paper '{sim_list[0].get('paper_id', 'unknown')}'. Note: textual/semantic similarity is not proof of plagiarism.",
                    recommendation="Explicitly cite and contrast with the closely related corpus work to clarify incremental novelty.",
                    confidence=0.78,
                )
            )
        else:
            score += 10.0
            strengths.append(f"Distinct from indexed corpus papers (max similarity {max_sim:.2f}).")

    if not findings and contrib_matches:
        m = contrib_matches[0]
        findings.append(
            Finding(
                dimension="novelty",
                severity="info",
                location="Introduction",
                evidence=extract_snippet(cleaned, max(0, m.start() - 20), 140),
                recommendation="Contribution claims are well-grounded in prior-work context.",
                confidence=0.78,
            )
        )

    score = round(max(0.0, min(100.0, score)), 2)
    confidence = round(0.75 if prior_matches else 0.5, 2)

    return DimensionAssessment(
        dimension="novelty",
        score=score,
        summary=f"Contribution markers={len(contrib_matches)}, prior-work markers={len(prior_matches)}, corpus_matches={len(sim_list)}.",
        confidence=confidence,
        findings=findings,
        strengths=strengths,
        weaknesses=weaknesses,
        metrics={
            "contribution_markers": len(contrib_matches),
            "prior_work_markers": len(prior_matches),
            "max_corpus_similarity": round(max_sim, 4),
        },
    ).model_dump()
