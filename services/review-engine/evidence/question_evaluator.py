"""Question-level manuscript evaluator producing standardized 14-field review records."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from services.review_engine.evidence.models import extract_snippet
from services.review_engine.prompts.questionnaire_loader import load_questionnaire
from services.review_engine.scoring.scorer import question_score_to_status

MODEL_VERSION = "raly-heuristic-v1.0.0"

DOI_EXTRACT_PATTERN = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", re.IGNORECASE)


def _score_from_ratio(ratio: float) -> int:
    """Convert a [0.0, 1.0] signal ratio to an integer 1..5 score."""
    if ratio >= 0.85:
        return 5
    if ratio >= 0.65:
        return 4
    if ratio >= 0.45:
        return 3
    if ratio >= 0.25:
        return 2
    return 1


def _locate_quote_page(
    quote_pattern: re.Pattern[str] | None,
    text: str,
    pages: list[Any] | None,
) -> tuple[str, int | None]:
    """Locate a relevant evidence quote and its 1-indexed page number if available."""
    if pages and quote_pattern:
        for page in pages:
            p_text = getattr(page, "text", "")
            m = quote_pattern.search(p_text)
            if m:
                return (
                    extract_snippet(p_text, max(0, m.start() - 25), 160),
                    getattr(page, "page_number", None),
                )
    if quote_pattern:
        m = quote_pattern.search(text)
        if m:
            return extract_snippet(text, max(0, m.start() - 25), 160), (1 if pages else None)
    return extract_snippet(text, 0, 160), (1 if pages else None)


def evaluate_questionnaire(
    *,
    paper_id: str,
    text: str,
    assessments: dict[str, dict[str, Any]],
    similarity_matches: list[dict[str, Any]] | None = None,
    pages: list[Any] | None = None,
    model_version: str = MODEL_VERSION,
) -> list[dict[str, Any]]:
    """
    Evaluate every question in the versioned questionnaire and return records containing:
    paper_id, review_dimension, question_id, question_text, score, evidence_quote,
    page_number, section_name, supporting_source_dois, recommendation, confidence,
    assessment_status, model_version, review_timestamp.
    """
    config = load_questionnaire()
    questions = config.get("questions", [])
    timestamp = datetime.now(UTC).isoformat()

    # Collect verified DOIs from manuscript + corpus similarity matches
    text_dois = sorted(set(DOI_EXTRACT_PATTERN.findall(text)))[:5]
    corpus_dois = [
        str(m["paper_id"]).removeprefix("doi:")
        for m in (similarity_matches or [])
        if str(m.get("paper_id", "")).startswith("doi:")
    ]
    supporting_dois = sorted(set(text_dois + corpus_dois))[:5]

    records: list[dict[str, Any]] = []
    for q in questions:
        dim = q["review_dimension"]
        signal_key = q["signal_key"]
        dim_res = assessments.get(dim, {})
        metrics = dim_res.get("metrics", {})
        dim_score = float(dim_res.get("score", 50.0))
        confidence = float(dim_res.get("confidence", 0.6))

        score_1_5, section_name, pattern, rec = _evaluate_signal(
            signal_key=signal_key,
            dim_score=dim_score,
            metrics=metrics,
        )
        evidence_quote, page_number = _locate_quote_page(pattern, text, pages)

        records.append(
            {
                "paper_id": paper_id,
                "review_dimension": dim,
                "question_id": q["question_id"],
                "question_text": q["question_text"],
                "score": score_1_5,
                "evidence_quote": evidence_quote,
                "page_number": page_number,
                "section_name": section_name,
                "supporting_source_dois": supporting_dois if dim in {"citations", "novelty"} else [],
                "recommendation": rec,
                "confidence": round(confidence, 2),
                "assessment_status": question_score_to_status(score_1_5),
                "model_version": model_version,
                "review_timestamp": timestamp,
            }
        )

    return records


def _evaluate_signal(
    *,
    signal_key: str,
    dim_score: float,
    metrics: dict[str, Any],
) -> tuple[int, str, re.Pattern[str] | None, str]:
    """Map question signal_key and dimension metrics to (1-5 score, section, quote pattern, recommendation)."""
    if signal_key == "formal_tone":
        informal = int(metrics.get("informal_count", 0))
        score = 5 if informal == 0 else (3 if informal <= 2 else 1)
        rec = (
            "Maintain formal academic tone."
            if score >= 4
            else "Replace informal expressions and contractions with formal academic phrasing."
        )
        return score, "Body Text", re.compile(r"\b(we|our|this|the)\b", re.IGNORECASE), rec

    if signal_key == "readability_and_typos":
        repeated = int(metrics.get("repeated_word_count", 0))
        avg_len = float(metrics.get("avg_sentence_length", 20.0))
        score = 5 if (repeated == 0 and 10 <= avg_len <= 30) else (3 if repeated <= 1 else 2)
        rec = (
            "Sentence clarity and copyediting look solid."
            if score >= 4
            else "Fix repeated-word typos and split overly long sentences."
        )
        return score, "Body Text", None, rec

    if signal_key == "section_completeness":
        found = len(metrics.get("found_sections", []))
        score = _score_from_ratio(found / 7.0)
        missing = metrics.get("missing_sections", [])
        rec = (
            "All core academic sections are present."
            if not missing
            else f"Add or clearly label missing section(s): {', '.join(missing)}."
        )
        return score, "Document Outline", re.compile(r"\b(abstract|introduction)\b", re.IGNORECASE), rec

    if signal_key == "logical_ordering":
        in_order = bool(metrics.get("logical_order", True))
        score = 5 if in_order else 2
        rec = (
            "Section progression follows standard IMRaD order."
            if in_order
            else "Reorder sections to follow Abstract -> Introduction -> Related Work -> Methodology -> Results -> Conclusion -> References."
        )
        return score, "Document Outline", re.compile(r"\b(methodology|results|conclusion)\b", re.IGNORECASE), rec

    if signal_key == "citation_density":
        cites = int(metrics.get("intext_citation_count", 0))
        has_refs = bool(metrics.get("has_references_section", False))
        ratio = (0.6 if cites >= 8 else (0.35 if cites >= 3 else 0.1)) + (0.4 if has_refs else 0.0)
        score = _score_from_ratio(ratio)
        rec = (
            "In-text citations and bibliography are well-supported."
            if score >= 4
            else "Increase in-text citation coverage and ensure a complete References section is included."
        )
        return score, "References", re.compile(r"(\[\s*\d+|\bReferences\b)", re.IGNORECASE), rec

    if signal_key == "reference_integrity":
        ids = int(metrics.get("persistent_identifier_count", 0))
        recent = int(metrics.get("recent_year_mentions", 0))
        ratio = (0.5 if ids >= 2 else (0.25 if ids == 1 else 0.0)) + (0.5 if recent >= 2 else 0.2)
        score = _score_from_ratio(ratio)
        rec = (
            "References include persistent identifiers and recent literature."
            if score >= 4
            else "Include DOIs/arXiv IDs and ensure recent (2022-2026) studies are cited."
        )
        return score, "References", DOI_EXTRACT_PATTERN, rec

    if signal_key == "dataset_and_baselines":
        matched = set(metrics.get("matched_signals", []))
        ratio = (0.5 if "dataset" in matched else 0.0) + (0.5 if "baselines" in matched else 0.0)
        score = _score_from_ratio(ratio)
        rec = (
            "Dataset and baseline comparisons are clearly specified."
            if score >= 4
            else "Specify dataset details, sample size, and strong baseline comparisons."
        )
        return score, "Methodology", re.compile(r"\b(dataset|corpus|baseline|benchmark)\b", re.IGNORECASE), rec

    if signal_key == "metrics_ablation_limitations":
        matched = set(metrics.get("matched_signals", []))
        hits = sum(1 for k in ("metrics", "ablation", "limitations") if k in matched)
        score = _score_from_ratio(hits / 3.0)
        rec = (
            "Metrics, ablations, and limitations are documented."
            if score >= 4
            else "Report statistical significance, ablation studies, and methodological limitations."
        )
        return score, "Methodology", re.compile(r"\b(accuracy|f1|ablation|limitation)\b", re.IGNORECASE), rec

    if signal_key == "novelty_vs_prior_work":
        prior = int(metrics.get("prior_work_markers", 0))
        contrib = int(metrics.get("contribution_markers", 0))
        ratio = (0.6 if prior >= 2 else (0.3 if prior == 1 else 0.0)) + (0.4 if contrib >= 1 else 0.0)
        score = _score_from_ratio(ratio)
        rec = (
            "Novelty claims are well-grounded in prior-work comparisons."
            if score >= 4
            else "Compare the proposed method against the closest relevant studies and explicitly state the differences."
        )
        return score, "Introduction / Related Work", re.compile(r"\b(novel|propose|prior work|previous studies|unlike)\b", re.IGNORECASE), rec

    if signal_key == "contribution_distinctness":
        max_sim = float(metrics.get("max_corpus_similarity", 0.0))
        contrib = int(metrics.get("contribution_markers", 0))
        score = 4 if (contrib >= 1 and max_sim < 0.85) else (3 if contrib >= 1 else 2)
        rec = (
            "Contributions are distinct from indexed corpus works."
            if score >= 4
            else "Clarify incremental novelty relative to closely related literature."
        )
        return score, "Introduction", re.compile(r"\b(contribution|introduce|outperforms)\b", re.IGNORECASE), rec

    if signal_key == "quantitative_evidence":
        quant = int(metrics.get("quantitative_markers", 0))
        score = 5 if quant >= 3 else (3 if quant >= 1 else 1)
        rec = (
            "Quantitative results and visual evidence are well-presented."
            if score >= 4
            else "Include quantitative tables, figures, and variance/confidence reporting."
        )
        return score, "Results", re.compile(r"\b(Table\s+\d+|Figure\s+\d+|\d+\.\d+%)\b", re.IGNORECASE), rec

    if signal_key == "artifacts_and_hyperparams":
        code = bool(metrics.get("code_available", False))
        hyper = int(metrics.get("hyperparameter_markers", 0))
        ratio = (0.6 if code else 0.0) + (0.4 if hyper >= 2 else (0.2 if hyper == 1 else 0.0))
        score = _score_from_ratio(ratio)
        rec = (
            "Code/artifact links and hyperparameters are disclosed."
            if score >= 4
            else "Provide a public code/data repository link and document random seeds/hyperparameters."
        )
        return score, "Results / Reproducibility", re.compile(r"(github\.com|gitlab\.com|random seed|batch size)", re.IGNORECASE), rec

    return _score_from_ratio(dim_score / 100.0), "General", None, "Review and refine this dimension."
