"""Pydantic schemas for paper quality review, 14-field questionnaire output, and SaaS scoring."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EditorDecisionType = Literal["accept", "minor_revision", "major_revision", "reject"]


class EditorDecisionRequest(BaseModel):
    decision: EditorDecisionType
    notes: str | None = None
    author_email: str | None = None
    paper_title: str | None = None
    send_email: bool = True


class QuestionReviewResponseSchema(BaseModel):
    """Standardized 14-field review output for each questionnaire item."""

    model_config = ConfigDict(from_attributes=True)

    paper_id: str
    review_dimension: str
    question_id: str
    question_text: str
    score: int | None = None
    evidence_quote: str
    page_number: int | None = None
    section_name: str | None = None
    supporting_source_dois: list[str] = Field(default_factory=list)
    recommendation: str
    confidence: float
    assessment_status: str
    model_version: str
    review_timestamp: datetime | str


class ReviewTextRequest(BaseModel):
    paper_id: str
    text: str
    total_pages: int = Field(default=1, ge=1)
    paid_access: bool = False
    check_similarity: bool = True
    llm_model: str = "heuristic:default"
    domain: str = "auto"
    document_type: str = "research_paper"


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    review_id: str
    paper_id: str
    status: str
    rubric_version: str
    overall_score: float | None = None
    grade: str | None = None
    suggested_decision: str | None = None
    editor_decision: str | None = None
    editor_notes: str | None = None
    decided_at: datetime | None = None
    email_notification: dict[str, Any] | None = None
    calibration_disclaimer: str = (
        "These bands should be calibrated against human-reviewed papers before being used "
        "in production. They are not equivalent to journal acceptance probabilities."
    )
    document_type_context: dict[str, Any] | None = None
    domain_context: dict[str, Any] | None = None
    dimensions: dict[str, Any] = Field(default_factory=dict)
    question_responses: list[QuestionReviewResponseSchema] = Field(default_factory=list)
    findings: list[dict[str, Any]] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    similarity_matches: list[dict[str, Any]] = Field(default_factory=list)
    total_pages: int = 0
    analyzed_pages: int = 0
    free_pages_used: int = 0
    billable_pages: int = 0
    billing_tier: str = "free"
