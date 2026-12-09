"""Database ORM models for papers, vector chunks, and ingestion jobs."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from packages.database.models.base import Base

DEFAULT_EMBEDDING_DIM = 384


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _new_id() -> str:
    return str(uuid.uuid4())


class PortableJSONB(TypeDecorator):
    """Uses JSONB on PostgreSQL and standard JSON on other dialects (e.g. SQLite)."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())
        return dialect.type_descriptor(JSON())


class EmbeddingVector(TypeDecorator):
    """Uses pgvector Vector(dim) on PostgreSQL and JSON float list on SQLite for testing."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = DEFAULT_EMBEDDING_DIM) -> None:
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(JSON())


class Paper(Base):
    """Metadata and local storage provenance for an academic paper."""

    __tablename__ = "papers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_id)
    paper_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    doi: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)
    arxiv_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    pmc_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    openalex_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    title: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
    authors: Mapped[list[str]] = mapped_column(PortableJSONB, nullable=False, default=list)
    affiliations: Mapped[list[str]] = mapped_column(PortableJSONB, nullable=False, default=list)
    publication_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    published_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    venue: Mapped[str | None] = mapped_column(String(512), nullable=True)
    publisher: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)

    is_open_access: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    oa_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    license: Mapped[str | None] = mapped_column(String(128), nullable=True)

    pdf_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    pdf_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    pdf_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pdf_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    download_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    vector_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(
        PortableJSONB, nullable=False, default=dict
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    chunks: Mapped[list[PaperChunk]] = relationship(
        "PaperChunk",
        back_populates="paper",
        cascade="all, delete-orphan",
    )


class PaperChunk(Base):
    """Chunked full-text segment with vector embedding stored in pgvector."""

    __tablename__ = "paper_chunks"
    __table_args__ = (
        UniqueConstraint("paper_id", "chunk_index", name="uq_paper_chunk_index"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_id)
    paper_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("papers.paper_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    section_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(DEFAULT_EMBEDDING_DIM).with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        PortableJSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    paper: Mapped[Paper] = relationship("Paper", back_populates="chunks")


class IngestionJob(Base):
    """Tracks batch open-access collection & vectorization bot runs."""

    __tablename__ = "ingestion_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_id)
    job_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    query: Mapped[str | None] = mapped_column(Text, nullable=True)
    publisher_filter: Mapped[list[str]] = mapped_column(
        PortableJSONB, nullable=False, default=list
    )
    target_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    collected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    downloaded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    indexed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    error_log: Mapped[list[str]] = mapped_column(PortableJSONB, nullable=False, default=list)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
