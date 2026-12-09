"""Paper quality review, PDF upload analysis, questionnaire, and SaaS scoring routes."""

from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from packages.database.models.review import PaperReview
from packages.database.repositories.review_repository import ReviewRepository
from services.review_engine_bridge import ensure_review_engine_registered
from services.search.pipeline import PaperVectorizationPipeline
from services.search.vector_store.pgvector_store import PgVectorStore
from sqlalchemy.orm import Session

from app.dependencies.database import get_db
from app.schemas.review import (
    QuestionReviewResponseSchema,
    ReviewResponse,
    ReviewTextRequest,
)

ensure_review_engine_registered()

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
from services.review_engine.scoring.scorer import (
    CALIBRATION_DISCLAIMER,
    FREE_PAGE_ALLOWANCE,
    SaaSScoringEngine,
)

SUPPORTED_EXTENSIONS: set[str] = _load_document_extractor().SUPPORTED_EXTENSIONS

router = APIRouter(prefix="/api/v1/reviews", tags=["reviews"])


def _build_similarity_fn(db: Session, enabled: bool) -> Any:
    if not enabled:
        return None
    pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(db))

    def _search(query_text: str) -> list[dict[str, Any]]:
        matches = pipeline.semantic_search(query_text, top_k=5)
        return [
            {
                "paper_id": m.paper_id,
                "chunk_id": m.chunk_id,
                "score": round(m.score, 4),
                "page_number": m.page_number,
                "note": "Semantic/textual similarity; not proof of plagiarism.",
            }
            for m in matches
        ]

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
        dimensions=report["dimensions"],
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


@router.post("/analyze-text", response_model=ReviewResponse)
def analyze_text(
    payload: ReviewTextRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ReviewResponse:
    """Analyze manuscript text across all 6 quality dimensions + 1-5 questionnaire and persist."""
    generator = ReviewReportGenerator(
        similarity_search_fn=_build_similarity_fn(db, payload.check_similarity),
    )
    report = generator.review_text(
        paper_id=payload.paper_id,
        text=payload.text,
        total_pages=payload.total_pages,
        paid_access=payload.paid_access,
    )
    _persist_report(db, report)
    return ReviewResponse(**report)


@router.post("/analyze-pdf", response_model=ReviewResponse)
async def analyze_uploaded_pdf(
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    paper_id: Annotated[str, Form()] = "uploaded-paper",
    paid_access: Annotated[bool, Form()] = False,
    check_similarity: Annotated[bool, Form()] = True,
) -> ReviewResponse:
    """Upload a PDF, apply SaaS freemium page metering (2 free pages), and generate a quality report."""
    content = await file.read()
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as tmp:
        tmp.write(content)
        tmp.flush()
        generator = ReviewReportGenerator(
            similarity_search_fn=_build_similarity_fn(db, check_similarity),
        )
        report = generator.review_pdf(
            paper_id=paper_id,
            pdf_path=Path(tmp.name),
            paid_access=paid_access,
        )

    _persist_report(db, report)
    return ReviewResponse(**report)


@router.post("/analyze-document", response_model=ReviewResponse)
async def analyze_uploaded_document(
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    paper_id: Annotated[str, Form()] = "uploaded-paper",
    paid_access: Annotated[bool, Form()] = False,
    check_similarity: Annotated[bool, Form()] = True,
) -> ReviewResponse:
    """Upload any supported document (.pdf, .md, .txt, .doc, .docx, .rtf, .tex, .html, .htm) and generate a quality report."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {suffix or 'unknown'}. Supported: {sorted(SUPPORTED_EXTENSIONS)}",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
        tmp.write(content)
        tmp.flush()
        generator = ReviewReportGenerator(
            similarity_search_fn=_build_similarity_fn(db, check_similarity),
        )
        try:
            report = generator.review_document(
                paper_id=paper_id,
                file_path=Path(tmp.name),
                paid_access=paid_access,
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
