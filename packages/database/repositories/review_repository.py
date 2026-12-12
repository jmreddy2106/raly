"""Repository for PaperReview, ReviewQuestion, and ReviewQuestionResponse persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from packages.database.models.review import (
    PaperReview,
    ReviewQuestion,
    ReviewQuestionResponse,
)


class ReviewRepository:
    """Data-access layer for paper quality reviews and questionnaire responses."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, review: PaperReview) -> PaperReview:
        self.session.add(review)
        self.session.flush()
        return review

    def save_with_questions(
        self,
        review: PaperReview,
        question_records: list[dict[str, Any]],
    ) -> PaperReview:
        self.session.add(review)
        for rec in question_records:
            self.session.add(ReviewQuestionResponse(**rec, review_id=review.review_id))
        self.session.flush()
        return review

    def get_by_review_id(self, review_id: str) -> PaperReview | None:
        return self.session.scalar(select(PaperReview).where(PaperReview.review_id == review_id))

    def list_by_paper_id(self, paper_id: str) -> list[PaperReview]:
        stmt = (
            select(PaperReview)
            .where(PaperReview.paper_id == paper_id)
            .order_by(PaperReview.created_at.desc())
        )
        return list(self.session.scalars(stmt).all())

    def get_question_responses(self, review_id: str) -> list[ReviewQuestionResponse]:
        stmt = (
            select(ReviewQuestionResponse)
            .where(ReviewQuestionResponse.review_id == review_id)
            .order_by(ReviewQuestionResponse.review_dimension, ReviewQuestionResponse.question_id)
        )
        return list(self.session.scalars(stmt).all())

    def seed_questions(self, questions: list[dict[str, Any]], rubric_version: str = "v1.0.0") -> int:
        count = 0
        for q in questions:
            existing = self.session.scalar(
                select(ReviewQuestion).where(ReviewQuestion.question_id == q["question_id"])
            )
            if existing is None:
                self.session.add(
                    ReviewQuestion(
                        question_id=q["question_id"],
                        review_dimension=q["review_dimension"],
                        question_text=q["question_text"],
                        rubric_version=rubric_version,
                        signal_key=q["signal_key"],
                        is_active=True,
                    )
                )
                count += 1
        self.session.flush()
        return count

    def list_active_questions(self) -> list[ReviewQuestion]:
        stmt = select(ReviewQuestion).where(ReviewQuestion.is_active.is_(True))
        return list(self.session.scalars(stmt).all())

    def record_editor_decision(
        self,
        review_id: str,
        *,
        decision: str,
        notes: str | None = None,
    ) -> PaperReview | None:
        review = self.get_by_review_id(review_id)
        if review is None:
            return None
        review.editor_decision = decision
        review.editor_notes = notes
        review.decided_at = datetime.now(UTC)
        self.session.flush()
        return review
