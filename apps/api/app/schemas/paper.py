"""Pydantic API schemas aligned with packages/contracts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PaperResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    paper_id: str
    title: str
    doi: str | None = None
    arxiv_id: str | None = None
    pmc_id: str | None = None
    openalex_id: str | None = None
    authors: list[str] = Field(default_factory=list)
    affiliations: list[str] = Field(default_factory=list)
    publication_year: int | None = None
    published_date: str | None = None
    venue: str | None = None
    publisher: str | None = None
    source: str | None = None
    is_open_access: bool = False
    oa_status: str | None = None
    license: str | None = None
    pdf_url: str | None = None
    pdf_uri: str | None = None
    pdf_sha256: str | None = None
    pdf_size_bytes: int | None = None
    download_status: str = "pending"
    vector_status: str = "pending"
    abstract: str | None = None


class PaperListResponse(BaseModel):
    total: int
    items: list[PaperResponse]


class IngestDOIRequest(BaseModel):
    doi: str
    download_pdf: bool = True
    vectorize: bool = True


class IngestDOIResponse(BaseModel):
    paper: PaperResponse
    indexed_chunks: int = 0


class CollectPapersRequest(BaseModel):
    query: str = "machine learning"
    target_count: int = Field(default=50, ge=1, le=5000)
    publishers: list[str] = Field(
        default_factory=lambda: ["arxiv", "mdpi", "springer", "acm", "ieee"]
    )
    download_pdfs: bool = True
    vectorize: bool = False


class CollectPapersResponse(BaseModel):
    job_id: str
    target_count: int
    collected_count: int
    downloaded_count: int
    skipped_count: int
    failed_count: int
    per_publisher: dict[str, int]


class IngestionJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_name: str
    source: str
    query: str | None = None
    publisher_filter: list[str] = Field(default_factory=list)
    target_count: int
    collected_count: int
    downloaded_count: int
    indexed_count: int
    failed_count: int
    status: str
    error_log: list[str] = Field(default_factory=list)


class SemanticSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=10, ge=1, le=100)
    publisher: str | None = None
    paper_id: str | None = None


class SearchMatchResponse(BaseModel):
    chunk_id: str
    paper_id: str
    chunk_index: int
    content: str
    score: float
    page_number: int | None = None
    section_name: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class SemanticSearchResponse(BaseModel):
    query: str
    matches: list[SearchMatchResponse]
