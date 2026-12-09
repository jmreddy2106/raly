"""Research methodology and experimental validity assessment module (25% suggested weight)."""

from __future__ import annotations

import re

from services.review_engine.evidence.models import (
    DimensionAssessment,
    Finding,
    extract_snippet,
)

METHODOLOGY_SIGNALS = {
    "dataset": re.compile(r"\b(dataset|corpus|benchmark|sample size|participants|n\s*=\s*\d+)\b", re.IGNORECASE),
    "baselines": re.compile(r"\b(baseline|state-of-the-art|sota|compared against|comparison)\b", re.IGNORECASE),
    "metrics": re.compile(r"\b(accuracy|f1|precision|recall|auc|rmse|mae|bleu|rouge|latency|p-value|confidence interval)\b", re.IGNORECASE),
    "ablation": re.compile(r"\b(ablation|sensitivity analysis|hyperparameter|cross-validation|k-fold)\b", re.IGNORECASE),
    "limitations": re.compile(r"\b(limitation|limitations|threats to validity|future work|ethical)\b", re.IGNORECASE),
}


def assess(text: str) -> dict:
    """Return an evidence-backed assessment for research methodology and experimental validity."""
    cleaned = text.strip()
    if len(cleaned) < 40:
        return DimensionAssessment(
            dimension="methodology",
            score=15.0,
            summary="Insufficient text to evaluate research methodology.",
            confidence=0.2,
            findings=[
                Finding(
                    dimension="methodology",
                    severity="high",
                    location="Methodology",
                    evidence=extract_snippet(cleaned, 0, 100),
                    recommendation="Provide full methodology and experimental setup details.",
                    confidence=0.9,
                )
            ],
            weaknesses=["Methodology details missing."],
        ).model_dump()

    matched: dict[str, str] = {}
    missing: list[str] = []

    for signal_name, pattern in METHODOLOGY_SIGNALS.items():
        m = pattern.search(cleaned)
        if m:
            matched[signal_name] = extract_snippet(cleaned, max(0, m.start() - 25), 130)
        else:
            missing.append(signal_name)

    score = 25.0 + (len(matched) / len(METHODOLOGY_SIGNALS)) * 75.0
    findings: list[Finding] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    if matched:
        strengths.append(f"Methodology covers: {', '.join(matched.keys())}.")

    recommendations_map = {
        "dataset": "Clearly specify the dataset, sample size, split protocol, and inclusion criteria.",
        "baselines": "Include strong, up-to-date baseline comparisons to validate experimental gains.",
        "metrics": "Define quantitative evaluation metrics and report statistical significance (e.g. p-values or confidence intervals).",
        "ablation": "Add ablation studies or cross-validation to isolate the contribution of each component.",
        "limitations": "Discuss methodological limitations and threats to internal/external validity.",
    }

    for gap in missing:
        findings.append(
            Finding(
                dimension="methodology",
                severity="high" if gap in {"dataset", "metrics", "baselines"} else "medium",
                location="Methodology / Experimental Setup",
                evidence=f"No explicit '{gap}' evidence found in manuscript text.",
                recommendation=recommendations_map[gap],
                confidence=0.8,
            )
        )
        weaknesses.append(f"Missing explicit {gap} details.")

    if not findings:
        first_excerpt = next(iter(matched.values()))
        findings.append(
            Finding(
                dimension="methodology",
                severity="info",
                location="Methodology",
                evidence=first_excerpt,
                recommendation="Experimental design covers datasets, baselines, metrics, ablations, and limitations.",
                confidence=0.85,
            )
        )

    score = round(max(0.0, min(100.0, score)), 2)
    confidence = round(0.55 + (len(matched) / len(METHODOLOGY_SIGNALS)) * 0.35, 2)

    return DimensionAssessment(
        dimension="methodology",
        score=score,
        summary=f"Detected {len(matched)}/{len(METHODOLOGY_SIGNALS)} key experimental validity signals.",
        confidence=confidence,
        findings=findings,
        strengths=strengths,
        weaknesses=weaknesses,
        metrics={
            "matched_signals": list(matched.keys()),
            "missing_signals": missing,
        },
    ).model_dump()
