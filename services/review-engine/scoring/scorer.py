"""SaaS weighted scoring engine, 1-5 questionnaire formula, descriptive bands, and page metering."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.review_engine.prompts.rubric_v1 import (
    DEFAULT_DIMENSION_WEIGHTS,
    DIMENSION_LABELS,
    RUBRIC_VERSION,
)

FREE_PAGE_ALLOWANCE: int | None = None

CALIBRATION_DISCLAIMER = (
    "These bands should be calibrated against human-reviewed papers before being used "
    "in production. They are not equivalent to journal acceptance probabilities."
)


@dataclass(frozen=True)
class MeteringResult:
    """Page-scanning summary (entire paper always analyzed)."""

    total_pages: int
    analyzed_pages: int
    free_pages_used: int
    billable_pages: int
    billing_tier: str


def compute_page_metering(*, total_pages: int, paid_access: bool = True) -> MeteringResult:
    """
    Scan the entire paper without a page cap.
    `paid_access` is retained for API backwards compatibility.
    """
    safe_total = max(0, total_pages)
    return MeteringResult(
        total_pages=safe_total,
        analyzed_pages=safe_total,
        free_pages_used=safe_total,
        billable_pages=0,
        billing_tier="full_paper",
    )


def suggest_editor_decision(overall_score: float, dimensions: dict[str, Any]) -> str:
    """
    Advisory decision for journal/conference editors (accept, minor_revision, major_revision, reject).
    Editors always make the final decision.
    """
    dim_scores = [
        float(d["score"])
        for d in dimensions.values()
        if isinstance(d, dict) and d.get("score") is not None
    ]
    min_dim = min(dim_scores) if dim_scores else overall_score
    if overall_score >= 85.0 and min_dim >= 70.0:
        return "accept"
    if overall_score >= 70.0 and min_dim >= 55.0:
        return "minor_revision"
    if overall_score >= 50.0:
        return "major_revision"
    return "reject"


def score_to_band(score: float) -> str:
    """
    Map a 0-100 score to descriptive assessment bands:
    - 90-100: Excellent
    - 75-89: Good
    - 60-74: Needs improvement
    - 40-59: Weak
    - Below 40: Major concerns
    """
    if score >= 90.0:
        return "Excellent"
    if score >= 75.0:
        return "Good"
    if score >= 60.0:
        return "Needs improvement"
    if score >= 40.0:
        return "Weak"
    return "Major concerns"


def question_score_to_status(score: int | None) -> str:
    """Map a 1-5 question score to its descriptive assessment status."""
    if score is None:
        return "Not applicable"
    return score_to_band((score / 5.0) * 100.0)


def compute_dimension_score(question_scores: list[int | None]) -> float | None:
    """
    Compute dimension score D out of 100 from applicable 1-5 question scores:
        D = (sum(s_i) / (5 * n)) * 100
    Returns None if there are no applicable questions.
    """
    applicable = [s for s in question_scores if s is not None]
    n = len(applicable)
    if n == 0:
        return None
    raw = (sum(applicable) / (5.0 * n)) * 100.0
    return round(max(0.0, min(100.0, raw)), 2)


class SaaSScoringEngine:
    """
    Aggregates applicable dimension scores D_j into overall score Q:
        Q = sum(w_j * D_j / 100)
    where w_j are percentage weights (normalized to sum to 100).
    """

    def __init__(self, weights: dict[str, float] | None = None) -> None:
        self.raw_weights = dict(weights or DEFAULT_DIMENSION_WEIGHTS)
        total_weight = sum(self.raw_weights.values())
        if total_weight <= 0:
            raise ValueError("Total dimension weight must be positive")
        self.total_weight = total_weight
        # Normalized percentage weights w_j summing to 100.0
        self.normalized_weights = {
            dim: w / total_weight for dim, w in self.raw_weights.items()
        }
        self.percentage_weights = {
            dim: round((w / total_weight) * 100.0, 2) for dim, w in self.raw_weights.items()
        }

    def aggregate(
        self,
        assessments: dict[str, dict[str, Any]],
        *,
        question_responses: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """
        Compute dimension scores D_j (from 1-5 questions if provided, else assessment score),
        then weighted overall score Q = sum(w_j * D_j / 100).
        """
        by_dim: dict[str, list[int | None]] = {}
        for qr in question_responses or []:
            by_dim.setdefault(qr["review_dimension"], []).append(qr.get("score"))

        applicable_dims: dict[str, float] = {}
        dimension_breakdown: dict[str, dict[str, Any]] = {}

        for dim, raw_w in self.raw_weights.items():
            assessment = assessments.get(dim, {})
            q_scores = by_dim.get(dim)
            if q_scores:
                d_score = compute_dimension_score(q_scores)
            else:
                d_score = float(assessment.get("score", 0.0))

            if d_score is not None:
                applicable_dims[dim] = d_score

            w_pct = self.percentage_weights[dim]
            contribution = (w_pct * (d_score or 0.0)) / 100.0

            dimension_breakdown[dim] = {
                "label": DIMENSION_LABELS.get(dim, dim),
                "score": round(d_score, 2) if d_score is not None else None,
                "band": score_to_band(d_score) if d_score is not None else "Not applicable",
                "raw_weight": raw_w,
                "percentage_weight": w_pct,
                "normalized_weight": round(self.normalized_weights[dim], 4),
                "weighted_contribution": round(contribution, 2),
                "applicable_questions": len([s for s in (q_scores or []) if s is not None]),
                "confidence": float(assessment.get("confidence", 0.0)),
                "summary": assessment.get("summary", ""),
                "metrics": assessment.get("metrics", {}),
            }

        # Re-normalize percentage weights over applicable dimensions so Q is in [0, 100]
        active_weight_sum = sum(self.raw_weights[d] for d in applicable_dims)
        overall = 0.0
        if active_weight_sum > 0:
            for d, d_score in applicable_dims.items():
                w_j = (self.raw_weights[d] / active_weight_sum) * 100.0
                overall += (w_j * d_score) / 100.0

        overall_rounded = round(max(0.0, min(100.0, overall)), 2)
        return {
            "rubric_version": RUBRIC_VERSION,
            "overall_score": overall_rounded,
            "grade": score_to_band(overall_rounded),
            "calibration_disclaimer": CALIBRATION_DISCLAIMER,
            "raw_weight_sum": round(self.total_weight, 4),
            "dimensions": dimension_breakdown,
        }
