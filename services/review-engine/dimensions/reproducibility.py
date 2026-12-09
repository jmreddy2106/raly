"""Results, evidence, and reproducibility assessment module (10% suggested weight)."""

from __future__ import annotations

import re

from services.review_engine.evidence.models import (
    DimensionAssessment,
    Finding,
    extract_snippet,
)

CODE_REPO_PATTERN = re.compile(
    r"(github\.com|gitlab\.com|huggingface\.co|zenodo\.org|code is available|open[- ]source)",
    re.IGNORECASE,
)
QUANT_RESULT_PATTERN = re.compile(r"(\bTable\s+\d+|\bFigure\s+\d+|\bFig\.\s*\d+|\d+\.\d+\s*%|±\s*\d)", re.IGNORECASE)
HYPERPARAM_PATTERN = re.compile(
    r"\b(learning rate|batch size|epochs|random seed|seed\s*=|gpu|hardware|hyperparameter|environment)\b",
    re.IGNORECASE,
)


def assess(text: str) -> dict:
    """Return an evidence-backed assessment for results, quantitative evidence, and reproducibility."""
    cleaned = text.strip()
    if len(cleaned) < 40:
        return DimensionAssessment(
            dimension="reproducibility",
            score=15.0,
            summary="Insufficient text to evaluate results and reproducibility.",
            confidence=0.2,
            findings=[
                Finding(
                    dimension="reproducibility",
                    severity="high",
                    location="Results / Appendix",
                    evidence=extract_snippet(cleaned, 0, 100),
                    recommendation="Provide quantitative results and reproducibility artifacts.",
                    confidence=0.9,
                )
            ],
            weaknesses=["Missing results and reproducibility details."],
        ).model_dump()

    code_match = CODE_REPO_PATTERN.search(cleaned)
    quant_matches = QUANT_RESULT_PATTERN.findall(cleaned)
    hyperparam_matches = HYPERPARAM_PATTERN.findall(cleaned)

    score = 30.0
    findings: list[Finding] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    if quant_matches:
        score += 30.0
        strengths.append(f"Provides quantitative evidence ({len(quant_matches)} table/figure/metric references).")
    else:
        findings.append(
            Finding(
                dimension="reproducibility",
                severity="high",
                location="Results",
                evidence="No Table/Figure references or quantitative percentage/variance metrics detected.",
                recommendation="Report quantitative results in tables/figures with variance or error bars.",
                confidence=0.82,
            )
        )
        weaknesses.append("Lacks quantitative tables, figures, or variance reporting.")

    if code_match:
        score += 25.0
        strengths.append("Discloses code or artifact availability.")
    else:
        findings.append(
            Finding(
                dimension="reproducibility",
                severity="medium",
                location="Reproducibility / Data Availability",
                evidence="No repository link (GitHub/GitLab/Zenodo/HuggingFace) or code availability statement found.",
                recommendation="Provide a public code/artifact repository link or reproducibility checklist.",
                confidence=0.84,
            )
        )
        weaknesses.append("No code or artifact availability link detected.")

    if hyperparam_matches:
        score += 15.0
        strengths.append("Documents implementation hyperparameters, seeds, or hardware setup.")
    else:
        findings.append(
            Finding(
                dimension="reproducibility",
                severity="low",
                location="Experimental Setup",
                evidence="No hyperparameters, random seeds, or hardware environment details detected.",
                recommendation="Document random seeds, hyperparameters, and compute hardware for exact reproduction.",
                confidence=0.76,
            )
        )
        weaknesses.append("Missing hyperparameter/seed/hardware configuration details.")

    if not findings:
        findings.append(
            Finding(
                dimension="reproducibility",
                severity="info",
                location="Results & Artifacts",
                evidence=extract_snippet(cleaned, code_match.start() if code_match else 0, 140),
                recommendation="Quantitative evidence and reproducibility artifacts are well-documented.",
                confidence=0.85,
            )
        )

    score = round(max(0.0, min(100.0, score)), 2)
    confidence = round(0.8 if quant_matches else 0.65, 2)

    return DimensionAssessment(
        dimension="reproducibility",
        score=score,
        summary=f"Quantitative markers={len(quant_matches)}, code_available={bool(code_match)}, hyperparam_markers={len(hyperparam_matches)}.",
        confidence=confidence,
        findings=findings,
        strengths=strengths,
        weaknesses=weaknesses,
        metrics={
            "quantitative_markers": len(quant_matches),
            "code_available": bool(code_match),
            "hyperparameter_markers": len(hyperparam_matches),
        },
    ).model_dump()
