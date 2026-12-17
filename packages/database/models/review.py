"""Database ORM models for paper quality reviews, versioned questions, and question responses."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from packages.database.models.base import Base
from packages.database.models.paper import PortableJSONB, _new_id, _utc_now


class PaperReview(Base):
    """Persisted multi-dimension quality review, findings, and SaaS metering record."""

    __tablename__ = "paper_reviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_id)
    review_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    paper_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", index=True)
    rubric_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1.0.0")

    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    grade: Mapped[str | None] = mapped_column(String(64), nullable=True)
    suggested_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    editor_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    editor_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    dimensions: Mapped[dict[str, Any]] = mapped_column(PortableJSONB, nullable=False, default=dict)
    domain_context: Mapped[dict[str, Any] | None] = mapped_column(PortableJSONB, nullable=True)
    document_type_context: Mapped[dict[str, Any] | None] = mapped_column(
        PortableJSONB, nullable=True
    )
    findings: Mapped[list[dict[str, Any]]] = mapped_column(PortableJSONB, nullable=False, default=list)
    strengths: Mapped[list[str]] = mapped_column(PortableJSONB, nullable=False, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(PortableJSONB, nullable=False, default=list)
    recommendations: Mapped[list[str]] = mapped_column(PortableJSONB, nullable=False, default=list)
    similarity_matches: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSONB, nullable=False, default=list
    )

    total_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    analyzed_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    free_pages_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    billable_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    billing_tier: Mapped[str] = mapped_column(String(32), nullable=False, default="free")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=lambda: datetime.now(UTC),
    )

    question_responses: Mapped[list[ReviewQuestionResponse]] = relationship(
        "ReviewQuestionResponse",
        back_populates="review",
        cascade="all, delete-orphan",
    )


class ReviewQuestion(Base):
    """Versioned review questionnaire catalog stored in PostgreSQL."""

    __tablename__ = "review_questions"

    question_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    review_dimension: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1.0.0")
    signal_key: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class ReviewQuestionResponse(Base):
    """Per-question evidence-backed review output record."""

    __tablename__ = "review_question_responses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_id)
    review_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("paper_reviews.review_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    paper_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    review_dimension: Mapped[str] = mapped_column(String(64), nullable=False)
    question_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_quote: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    supporting_source_dois: Mapped[list[str]] = mapped_column(
        PortableJSONB, nullable=False, default=list
    )
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    assessment_status: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    review_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    review: Mapped[PaperReview] = relationship("PaperReview", back_populates="question_responses")
