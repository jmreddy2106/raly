"""Repository for Paper and IngestionJob persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from packages.database.models.paper import IngestionJob, Paper


class PaperRepository:
    """Data-access layer for papers and ingestion jobs."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_paper_id(self, paper_id: str) -> Paper | None:
        return self.session.scalar(select(Paper).where(Paper.paper_id == paper_id))

    def get_by_doi(self, doi: str) -> Paper | None:
        normalized = doi.strip().lower().removeprefix("https://doi.org/").removeprefix("http://doi.org/")
        return self.session.scalar(select(Paper).where(func.lower(Paper.doi) == normalized))

    def get_by_arxiv_id(self, arxiv_id: str) -> Paper | None:
        return self.session.scalar(select(Paper).where(Paper.arxiv_id == arxiv_id))

    def upsert_paper(self, data: dict[str, Any]) -> Paper:
        """Insert or update a paper record, deduplicating by doi, arxiv_id, or paper_id."""
        existing: Paper | None = None
        if data.get("doi"):
            existing = self.get_by_doi(str(data["doi"]))
        if existing is None and data.get("arxiv_id"):
            existing = self.get_by_arxiv_id(str(data["arxiv_id"]))
        if existing is None and data.get("paper_id"):
            existing = self.get_by_paper_id(str(data["paper_id"]))

        if existing is not None:
            for key, value in data.items():
                if key in {"id", "created_at"}:
                    continue
                if value is not None:
                    setattr(existing, key, value)
            existing.updated_at = datetime.now(UTC)
            self.session.flush()
            return existing

        paper = Paper(**data)
        self.session.add(paper)
        self.session.flush()
        return paper

    def list_papers(
        self,
        *,
        publisher: str | None = None,
        download_status: str | None = None,
        vector_status: str | None = None,
        is_open_access: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Paper]:
        stmt = select(Paper).order_by(Paper.created_at.desc())
        if publisher:
            stmt = stmt.where(Paper.publisher == publisher.lower())
        if download_status:
            stmt = stmt.where(Paper.download_status == download_status)
        if vector_status:
            stmt = stmt.where(Paper.vector_status == vector_status)
        if is_open_access is not None:
            stmt = stmt.where(Paper.is_open_access == is_open_access)
        stmt = stmt.offset(offset).limit(limit)
        return list(self.session.scalars(stmt).all())

    def count_papers(self, publisher: str | None = None) -> int:
        stmt = select(func.count(Paper.id))
        if publisher:
            stmt = stmt.where(Paper.publisher == publisher.lower())
        return int(self.session.scalar(stmt) or 0)

    def create_job(self, job: IngestionJob) -> IngestionJob:
        self.session.add(job)
        self.session.flush()
        return job

    def get_job(self, job_id: str) -> IngestionJob | None:
        return self.session.scalar(select(IngestionJob).where(IngestionJob.id == job_id))
