"""Full paper quality report generator combining 6 dimensions, 1-5 questionnaire, corpus similarity, and SaaS metering."""

from __future__ import annotations

import importlib.util
import sys
import uuid
from pathlib import Path
from typing import Any

from services.review_engine.dimensions import (
    citations,
    grammar,
    methodology,
    novelty,
    reproducibility,
    structure,
)
from services.review_engine.domain.profiles import analyze_domain_context
from services.review_engine.evidence.models import Finding
from services.review_engine.evidence.question_evaluator import evaluate_questionnaire
from services.review_engine.evidence.research_gate import (
    DEFAULT_DOCUMENT_TYPE,
    classify_document_type,
    validate_document_structure,
)
from services.review_engine.llm.local_llm import generate_llm_insights
from services.review_engine.scoring.scorer import (
    CALIBRATION_DISCLAIMER,
    SaaSScoringEngine,
    compute_page_metering,
    suggest_editor_decision,
)


class ReviewReportGenerator:
    """Orchestrates multi-dimension paper evaluation and structured SaaS report generation."""

    def __init__(
        self,
        *,
        weights: dict[str, float] | None = None,
        similarity_search_fn: Any = None,
    ) -> None:
        self.scorer = SaaSScoringEngine(weights=weights)
        self.similarity_search_fn = similarity_search_fn

    def review_text(
        self,
        *,
        paper_id: str,
        text: str,
        total_pages: int = 1,
        paid_access: bool = False,
        review_id: str | None = None,
        pages: list[Any] | None = None,
        llm_model: str = "heuristic:default",
        domain: str = "auto",
        document_type: str = DEFAULT_DOCUMENT_TYPE,
    ) -> dict[str, Any]:
        """Run all 6 review dimensions + 1-5 questionnaire on manuscript text and return a complete report."""
        is_valid, _signals, reason = validate_document_structure(text, document_type=document_type)
        if not is_valid:
            raise ValueError(reason)

        doc_type_ctx = classify_document_type(text, requested_type=document_type)

        rid = review_id or f"rev-{uuid.uuid4().hex[:12]}"
        metering = compute_page_metering(total_pages=total_pages, paid_access=paid_access)

        similarity_matches: list[dict[str, Any]] = []
        if self.similarity_search_fn is not None and text.strip():
            similarity_matches = self.similarity_search_fn(text[:2000])

        assessments = {
            "grammar": grammar.assess(text),
            "structure": structure.assess(text),
            "citations": citations.assess(text),
            "methodology": methodology.assess(text),
            "novelty": novelty.assess(text, similarity_matches=similarity_matches),
            "reproducibility": reproducibility.assess(text),
        }

        question_responses = evaluate_questionnaire(
            paper_id=paper_id,
            text=text,
            assessments=assessments,
            similarity_matches=similarity_matches,
            pages=pages,
        )

        scored = self.scorer.aggregate(
            assessments,
            question_responses=question_responses,
        )

        domain_ctx = analyze_domain_context(text, requested_domain=domain)

        findings: list[dict[str, Any]] = []
        strengths: list[str] = []
        weaknesses: list[str] = []
        recommendations: list[str] = []

        for s in domain_ctx.get("contextual_strengths", []):
            if s not in strengths:
                strengths.append(s)
        for w in domain_ctx.get("contextual_weaknesses", []):
            if w not in weaknesses:
                weaknesses.append(w)
        for r in domain_ctx.get("contextual_recommendations", []):
            if r not in recommendations:
                recommendations.append(r)
        for f in domain_ctx.get("contextual_findings", []):
            findings.append(f)

        if not doc_type_ctx.get("matches_selected", True) and doc_type_ctx.get("confidence", 0.0) >= 0.7:
            findings.append(
                Finding(
                    dimension="structure",
                    severity="info",
                    location="Document Type Detection",
                    evidence=" ".join(doc_type_ctx.get("type_signals", [])),
                    recommendation=(
                        f"Selected type '{doc_type_ctx['effective_label']}', but structural signals align closer with "
                        f"'{doc_type_ctx['detected_label']}' ({int(doc_type_ctx['confidence'] * 100)}% confidence)."
                    ),
                    confidence=float(doc_type_ctx["confidence"]),
                ).model_dump()
            )

        for dim_name in self.scorer.raw_weights:
            dim_res = assessments.get(dim_name, {})
            for f in dim_res.get("findings", []):
                findings.append(f)
                rec = f.get("recommendation")
                if rec and f.get("severity") != "info" and rec not in recommendations:
                    recommendations.append(rec)
            for s in dim_res.get("strengths", []):
                if s not in strengths:
                    strengths.append(s)
            for w in dim_res.get("weaknesses", []):
                if w not in weaknesses:
                    weaknesses.append(w)

        llm_insights = generate_llm_insights(
            llm_model=llm_model,
            text=text,
            dimensions=scored["dimensions"],
            overall_score=scored["overall_score"],
            grade=scored["grade"],
        )
        if llm_insights is not None:
            strengths = llm_insights["strengths"] or strengths
            weaknesses = llm_insights["weaknesses"] or weaknesses
            recommendations = llm_insights["recommendations"] or recommendations

        suggested_decision = suggest_editor_decision(
            scored["overall_score"],
            scored["dimensions"],
        )

        return {
            "review_id": rid,
            "paper_id": paper_id,
            "status": "completed",
            "rubric_version": scored["rubric_version"],
            "overall_score": scored["overall_score"],
            "grade": scored["grade"],
            "suggested_decision": suggested_decision,
            "editor_decision": None,
            "editor_notes": None,
            "calibration_disclaimer": CALIBRATION_DISCLAIMER,
            "document_type_context": doc_type_ctx,
            "domain_context": {
                "domain_id": domain_ctx["domain_id"],
                "domain_label": domain_ctx["domain_label"],
                "detection_mode": domain_ctx["detection_mode"],
                "confidence": domain_ctx["confidence"],
                "coverage_percent": domain_ctx["coverage_percent"],
                "matched_keywords": domain_ctx["matched_keywords"],
                "criteria_met": domain_ctx["criteria_met"],
                "criteria_missing": domain_ctx["criteria_missing"],
                "manuscript_stats": domain_ctx["manuscript_stats"],
            },
            "dimensions": scored["dimensions"],
            "question_responses": question_responses,
            "findings": findings,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "recommendations": recommendations,
            "similarity_matches": similarity_matches,
            "total_pages": metering.total_pages,
            "analyzed_pages": metering.analyzed_pages,
            "free_pages_used": metering.free_pages_used,
            "billable_pages": metering.billable_pages,
            "billing_tier": metering.billing_tier,
        }

    def _review_pages(
        self,
        *,
        paper_id: str,
        pages: list[Any],
        paid_access: bool = True,
        review_id: str | None = None,
        llm_model: str = "heuristic:default",
        domain: str = "auto",
        document_type: str = DEFAULT_DOCUMENT_TYPE,
    ) -> dict[str, Any]:
        """Analyze all extracted pages of the paper without a page cap."""
        total_pages = len(pages)
        combined_text = "\n\n".join(p.text for p in pages)

        return self.review_text(
            paper_id=paper_id,
            text=combined_text,
            total_pages=total_pages,
            paid_access=paid_access,
            review_id=review_id,
            pages=pages,
            llm_model=llm_model,
            domain=domain,
            document_type=document_type,
        )

    def review_pdf(
        self,
        *,
        paper_id: str,
        pdf_path: str | Path,
        paid_access: bool = False,
        review_id: str | None = None,
        llm_model: str = "heuristic:default",
        domain: str = "auto",
        document_type: str = DEFAULT_DOCUMENT_TYPE,
    ) -> dict[str, Any]:
        """Extract pages from a PDF and generate a full-paper review."""
        from services.search.pipeline import _pdf_extractor

        pages = _pdf_extractor.extract_pages_from_pdf(pdf_path)
        return self._review_pages(
            paper_id=paper_id,
            pages=pages,
            paid_access=paid_access,
            review_id=review_id,
            llm_model=llm_model,
            domain=domain,
            document_type=document_type,
        )

    def review_document(
        self,
        *,
        paper_id: str,
        file_path: str | Path,
        paid_access: bool = False,
        review_id: str | None = None,
        llm_model: str = "heuristic:default",
        domain: str = "auto",
        document_type: str = DEFAULT_DOCUMENT_TYPE,
    ) -> dict[str, Any]:
        """Extract pages from any supported document format and generate a full-paper review."""
        doc_extractor = _load_document_extractor()
        pages = doc_extractor.extract_pages_from_file(file_path)
        return self._review_pages(
            paper_id=paper_id,
            pages=pages,
            paid_access=paid_access,
            review_id=review_id,
            llm_model=llm_model,
            domain=domain,
            document_type=document_type,
        )


def _load_document_extractor() -> Any:
    module_name = "raly_document_extractor"
    if module_name in sys.modules:
        return sys.modules[module_name]
    extractor_path = (
        Path(__file__).resolve().parents[2]
        / "document-processing"
        / "extraction"
        / "document_extractor.py"
    )
    spec = importlib.util.spec_from_file_location(module_name, extractor_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load document_extractor from {extractor_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod
