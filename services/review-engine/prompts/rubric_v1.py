"""Versioned scoring rubric and LLM prompt templates for Raly Review Engine."""

from __future__ import annotations

RUBRIC_VERSION = "v1.0.0"

# Suggested dimension weights from SaaS specification:
# 15% + 15% + 15% + 25% + 25% + 10% = 105% raw weight.
# The scoring engine normalizes by total weight (sum = 1.05) so final score stays in [0, 100].
DEFAULT_DIMENSION_WEIGHTS: dict[str, float] = {
    "grammar": 0.15,
    "structure": 0.15,
    "citations": 0.15,
    "methodology": 0.25,
    "novelty": 0.25,
    "reproducibility": 0.10,
}

DIMENSION_LABELS: dict[str, str] = {
    "grammar": "Grammar & Academic Writing Quality",
    "structure": "Structure & Organization",
    "citations": "Citation Quality & Reference Integrity",
    "methodology": "Research Methodology & Experimental Validity",
    "novelty": "Evidence-Based Novelty & Research Contribution",
    "reproducibility": "Results, Evidence & Reproducibility",
}

DIMENSION_PROMPTS: dict[str, str] = {
    "grammar": (
        "Assess academic writing clarity, grammar, tone, sentence variety, and punctuation. "
        "Cite exact manuscript excerpts with location, severity, recommendation, and confidence."
    ),
    "structure": (
        "Evaluate manuscript organization across Abstract, Introduction, Related Work, Methodology, "
        "Results, Discussion, Conclusion, and References. Cite structural gaps with evidence."
    ),
    "citations": (
        "Evaluate in-text citation density, reference list integrity, identifier completeness (DOI/arXiv), "
        "and recent literature coverage. Cite specific missing or malformed references."
    ),
    "methodology": (
        "Evaluate experimental design, datasets, baselines, evaluation metrics, ablations, statistical "
        "validity, and limitations. Cite supporting or missing methodological evidence."
    ),
    "novelty": (
        "Evaluate claimed contributions against prior-work coverage and corpus similarity. "
        "Do not claim novelty is established without sufficient prior-work comparison."
    ),
    "reproducibility": (
        "Evaluate quantitative evidence, error bars/variance, hyperparameters, hardware disclosure, "
        "and code/data availability for reproducibility."
    ),
}
