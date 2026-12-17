"""Paper quality review, PDF upload analysis, questionnaire, and SaaS scoring routes."""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from packages.database.models.review import PaperReview
from packages.database.repositories.paper_repository import PaperRepository
from packages.database.repositories.review_repository import ReviewRepository
from services.notifications.email_service import send_editor_decision_email
from services.review_engine_bridge import ensure_review_engine_registered
from services.search.pipeline import PaperVectorizationPipeline
from services.search.vector_store.pgvector_store import PgVectorStore
from sqlalchemy.orm import Session

from app.dependencies.database import get_db
from app.schemas.review import (
    EditorDecisionRequest,
    QuestionReviewResponseSchema,
    ReviewResponse,
    ReviewTextRequest,
)

ensure_review_engine_registered()

from services.review_engine.domain.profiles import list_domain_profiles
from services.review_engine.evidence.question_evaluator import evaluate_questionnaire  # noqa: F401
from services.review_engine.evidence.research_gate import list_document_types
from services.review_engine.llm.local_llm import list_available_local_models
from services.review_engine.prompts.questionnaire_loader import load_questionnaire
from services.review_engine.prompts.rubric_v1 import (
    DEFAULT_DIMENSION_WEIGHTS,
    DIMENSION_LABELS,
    RUBRIC_VERSION,
)
from services.review_engine.report_generation.generator import (
    ReviewReportGenerator,
    _load_document_extractor,
)
from services.review_engine.report_generation.pdf_exporter import (
    generate_review_pdf_bytes,
)
from services.review_engine.scoring.scorer import (
    CALIBRATION_DISCLAIMER,
    FREE_PAGE_ALLOWANCE,
    SaaSScoringEngine,
)

SUPPORTED_EXTENSIONS: set[str] = _load_document_extractor().SUPPORTED_EXTENSIONS

router = APIRouter(prefix="/api/v1/reviews", tags=["reviews"])


def _resolve_match_url(paper_id: str, paper: Any = None) -> str:
    if paper is not None:
        if getattr(paper, "pdf_url", None):
            return str(paper.pdf_url)
        if getattr(paper, "doi", None):
            return f"https://doi.org/{paper.doi}"
        if getattr(paper, "arxiv_id", None):
            return f"https://arxiv.org/abs/{paper.arxiv_id}"
    lower = paper_id.lower()
    if lower.startswith("doi:"):
        return f"https://doi.org/{paper_id[4:]}"
    if lower.startswith("arxiv:"):
        return f"https://arxiv.org/abs/{paper_id[6:]}"
    return f"/api/v1/papers/{paper_id}"


def _build_similarity_fn(db: Session, enabled: bool) -> Any:
    if not enabled:
        return None
    pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(db))
    paper_repo = PaperRepository(db)

    def _search(query_text: str) -> list[dict[str, Any]]:
        matches = pipeline.semantic_search(query_text, top_k=5)
        enriched: list[dict[str, Any]] = []
        for m in matches:
            paper = paper_repo.get_by_paper_id(m.paper_id)
            enriched.append(
                {
                    "paper_id": m.paper_id,
                    "title": getattr(paper, "title", None) if paper else None,
                    "url": _resolve_match_url(m.paper_id, paper),
                    "chunk_id": m.chunk_id,
                    "score": round(m.score, 4),
                    "page_number": m.page_number,
                    "note": "Semantic/textual similarity; not proof of plagiarism.",
                }
            )
        return enriched

    return _search


def _persist_report(db: Session, report: dict[str, Any]) -> None:
    repo = ReviewRepository(db)
    question_records = []
    for qr in report.get("question_responses", []):
        rec = dict(qr)
        if isinstance(rec.get("review_timestamp"), str):
            rec["review_timestamp"] = datetime.fromisoformat(rec["review_timestamp"])
        question_records.append(rec)

    review_row = PaperReview(
        review_id=report["review_id"],
        paper_id=report["paper_id"],
        status=report["status"],
        rubric_version=report["rubric_version"],
        overall_score=report["overall_score"],
        grade=report["grade"],
        suggested_decision=report.get("suggested_decision"),
        editor_decision=report.get("editor_decision"),
        editor_notes=report.get("editor_notes"),
        dimensions=report["dimensions"],
        domain_context=report.get("domain_context"),
        document_type_context=report.get("document_type_context"),
        findings=report["findings"],
        strengths=report["strengths"],
        weaknesses=report["weaknesses"],
        recommendations=report["recommendations"],
        similarity_matches=report["similarity_matches"],
        total_pages=report["total_pages"],
        analyzed_pages=report["analyzed_pages"],
        free_pages_used=report["free_pages_used"],
        billable_pages=report["billable_pages"],
        billing_tier=report["billing_tier"],
    )
    repo.save_with_questions(review_row, question_records)


@router.get("/rubric")
def get_scoring_rubric() -> dict[str, Any]:
    """Return active SaaS scoring rubric, descriptive bands, and calibration disclaimer."""
    scorer = SaaSScoringEngine()
    q_cfg = load_questionnaire()
    return {
        "rubric_version": RUBRIC_VERSION,
        "free_page_allowance": FREE_PAGE_ALLOWANCE,
        "calibration_disclaimer": CALIBRATION_DISCLAIMER,
        "descriptive_bands": q_cfg.get("descriptive_bands", []),
        "raw_weight_sum": round(scorer.total_weight, 4),
        "dimensions": {
            dim: {
                "label": DIMENSION_LABELS[dim],
                "suggested_weight": DEFAULT_DIMENSION_WEIGHTS[dim],
                "percentage_weight": scorer.percentage_weights[dim],
                "normalized_weight": round(scorer.normalized_weights[dim], 4),
            }
            for dim in DEFAULT_DIMENSION_WEIGHTS
        },
    }


@router.get("/questionnaire")
def get_questionnaire() -> dict[str, Any]:
    """Return the versioned review questionnaire configuration."""
    return load_questionnaire()


@router.get("/supported-formats")
def get_supported_formats() -> dict[str, list[str]]:
    """Return the list of supported document file extensions for upload."""
    return {"formats": sorted(SUPPORTED_EXTENSIONS)}


@router.get("/llm-models")
def get_local_llm_models() -> dict[str, list[dict[str, str]]]:
    """Return available local LLM models (Ollama, LM Studio/OpenAI-compatible, and offline heuristic)."""
    return {"models": list_available_local_models()}


@router.get("/domains")
def get_review_domains() -> dict[str, list[dict[str, Any]]]:
    """Return available domain profiles for contextual heuristic review."""
    return {"domains": list_domain_profiles()}


@router.get("/document-types")
def get_document_types() -> dict[str, list[dict[str, Any]]]:
    """Return supported manuscript document types for dropdown selection (default: research_paper)."""
    return {"document_types": list_document_types()}


@router.post("/analyze-text", response_model=ReviewResponse)
def analyze_text(
    payload: ReviewTextRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ReviewResponse:
    """Analyze manuscript text across all 6 quality dimensions + 1-5 questionnaire and persist."""
    if not payload.llm_model or not payload.llm_model.strip():
        raise HTTPException(status_code=400, detail="A Local LLM model must be selected.")
    generator = ReviewReportGenerator(
        similarity_search_fn=_build_similarity_fn(db, payload.check_similarity),
    )
    try:
        report = generator.review_text(
            paper_id=payload.paper_id,
            text=payload.text,
            total_pages=payload.total_pages,
            paid_access=payload.paid_access,
            llm_model=payload.llm_model,
            domain=payload.domain,
            document_type=payload.document_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _persist_report(db, report)
    return ReviewResponse(**report)


@contextmanager
def _temp_uploaded_file(content: bytes, suffix: str) -> Iterator[Path]:
    """Write uploaded bytes to a closed temp file for cross-platform reader access."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir) / f"upload{suffix}"
        tmp_path.write_bytes(content)
        yield tmp_path


@router.post("/analyze-pdf", response_model=ReviewResponse)
async def analyze_uploaded_pdf(
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    paper_id: Annotated[str, Form()] = "uploaded-paper",
    paid_access: Annotated[bool, Form()] = False,
    check_similarity: Annotated[bool, Form()] = True,
    llm_model: Annotated[str, Form()] = "heuristic:default",
    domain: Annotated[str, Form()] = "auto",
    document_type: Annotated[str, Form()] = "research_paper",
) -> ReviewResponse:
    """Upload a PDF and generate a full-paper quality report."""
    content = await file.read()
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")

    with _temp_uploaded_file(content, ".pdf") as tmp_path:
        generator = ReviewReportGenerator(
            similarity_search_fn=_build_similarity_fn(db, check_similarity),
        )
        try:
            report = generator.review_pdf(
                paper_id=paper_id,
                pdf_path=tmp_path,
                paid_access=paid_access,
                llm_model=llm_model,
                domain=domain,
                document_type=document_type,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    _persist_report(db, report)
    return ReviewResponse(**report)


@router.post("/analyze-document", response_model=ReviewResponse)
async def analyze_uploaded_document(
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    paper_id: Annotated[str, Form()] = "uploaded-paper",
    paid_access: Annotated[bool, Form()] = False,
    check_similarity: Annotated[bool, Form()] = True,
    llm_model: Annotated[str, Form()] = "heuristic:default",
    domain: Annotated[str, Form()] = "auto",
    document_type: Annotated[str, Form()] = "research_paper",
) -> ReviewResponse:
    """Upload any supported document (.pdf, .md, .txt, .doc, .docx, .rtf, .tex, .html, .htm) and generate a quality report."""
    if not llm_model or not llm_model.strip():
        raise HTTPException(status_code=400, detail="A Local LLM model must be selected.")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {suffix or 'unknown'}. Supported: {sorted(SUPPORTED_EXTENSIONS)}",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    with _temp_uploaded_file(content, suffix) as tmp_path:
        generator = ReviewReportGenerator(
            similarity_search_fn=_build_similarity_fn(db, check_similarity),
        )
        try:
            report = generator.review_document(
                paper_id=paper_id,
                file_path=tmp_path,
                paid_access=paid_access,
                llm_model=llm_model,
                domain=domain,
                document_type=document_type,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    _persist_report(db, report)
    return ReviewResponse(**report)


@router.get("/paper/{paper_id:path}", response_model=list[ReviewResponse])
def list_reviews_for_paper(
    paper_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> list[ReviewResponse]:
    repo = ReviewRepository(db)
    reviews = repo.list_by_paper_id(paper_id)
    results: list[ReviewResponse] = []
    for r in reviews:
        q_rows = repo.get_question_responses(r.review_id)
        resp = ReviewResponse.model_validate(r)
        resp.question_responses = [QuestionReviewResponseSchema.model_validate(q) for q in q_rows]
        results.append(resp)
    return results


@router.post("/{review_id}/decision", response_model=ReviewResponse)
def set_editor_decision(
    review_id: str,
    payload: EditorDecisionRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> ReviewResponse:
    """Record the editor's final decision and optionally notify the author(s) by email."""
    repo = ReviewRepository(db)
    review = repo.record_editor_decision(
        review_id,
        decision=payload.decision,
        notes=payload.notes,
    )
    if review is None:
        raise HTTPException(status_code=404, detail=f"Review not found: {review_id}")
    q_rows = repo.get_question_responses(review_id)
    resp = ReviewResponse.model_validate(review)
    resp.question_responses = [QuestionReviewResponseSchema.model_validate(q) for q in q_rows]

    if payload.send_email and payload.author_email:
        base_url = str(request.base_url).rstrip("/")
        report_url = f"{base_url}/api/v1/reviews/{review_id}/report.pdf"
        resp.email_notification = send_editor_decision_email(
            to_email=payload.author_email,
            paper_id=review.paper_id,
            paper_title=payload.paper_title,
            review_id=review_id,
            decision=payload.decision,
            overall_score=review.overall_score,
            grade=review.grade,
            editor_notes=payload.notes,
            report_url=report_url,
        )

    return resp


@router.get("/{review_id}/report.pdf")
def download_review_pdf(
    review_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Generate and download the full paper quality review report as a .pdf file."""
    repo = ReviewRepository(db)
    review = repo.get_by_review_id(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail=f"Review not found: {review_id}")
    q_rows = repo.get_question_responses(review_id)
    resp = ReviewResponse.model_validate(review)
    resp.question_responses = [QuestionReviewResponseSchema.model_validate(q) for q in q_rows]

    pdf_bytes = generate_review_pdf_bytes(resp.model_dump())
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="raly-review-{review_id}.pdf"'
        },
    )


@router.get("/{review_id}", response_model=ReviewResponse)
def get_review(
    review_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> ReviewResponse:
    repo = ReviewRepository(db)
    review = repo.get_by_review_id(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail=f"Review not found: {review_id}")
    q_rows = repo.get_question_responses(review_id)
    resp = ReviewResponse.model_validate(review)
    resp.question_responses = [QuestionReviewResponseSchema.model_validate(q) for q in q_rows]
    return resp
