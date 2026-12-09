"""Paper metadata, DOI ingestion, and collector bot API routes."""

from __future__ import annotations

import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from packages.database.repositories.paper_repository import PaperRepository
from services.ingestion.bot.collector import OpenAccessCollectorBot
from services.search.pipeline import PaperVectorizationPipeline
from services.search.vector_store.pgvector_store import PgVectorStore
from sqlalchemy.orm import Session

from app.dependencies.database import get_db
from app.schemas.paper import (
    CollectPapersRequest,
    CollectPapersResponse,
    IngestDOIRequest,
    IngestDOIResponse,
    IngestionJobResponse,
    PaperListResponse,
    PaperResponse,
)

router = APIRouter(prefix="/api/v1", tags=["papers"])


def get_collector_bot(session: Session) -> OpenAccessCollectorBot:
    pdf_dir = os.getenv("RALY_PDF_DIR", "data/pdfs")
    return OpenAccessCollectorBot(
        output_dir=pdf_dir,
        paper_repo=PaperRepository(session),
    )


@router.get("/papers", response_model=PaperListResponse)
def list_papers(
    db: Annotated[Session, Depends(get_db)],
    publisher: str | None = Query(default=None),
    download_status: str | None = Query(default=None),
    vector_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> PaperListResponse:
    repo = PaperRepository(db)
    items = repo.list_papers(
        publisher=publisher,
        download_status=download_status,
        vector_status=vector_status,
        limit=limit,
        offset=offset,
    )
    total = repo.count_papers(publisher=publisher)
    return PaperListResponse(
        total=total,
        items=[PaperResponse.model_validate(item) for item in items],
    )


@router.get("/papers/{paper_id:path}", response_model=PaperResponse)
def get_paper(paper_id: str, db: Annotated[Session, Depends(get_db)]) -> PaperResponse:
    repo = PaperRepository(db)
    paper = repo.get_by_paper_id(paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper not found: {paper_id}")
    return PaperResponse.model_validate(paper)


@router.post("/papers/ingest/doi", response_model=IngestDOIResponse)
def ingest_by_doi(
    payload: IngestDOIRequest,
    db: Annotated[Session, Depends(get_db)],
) -> IngestDOIResponse:
    bot = get_collector_bot(db)
    try:
        paper = bot.collect_by_doi(payload.doi, download_pdf=payload.download_pdf)
    finally:
        bot.close()

    if paper is None:
        raise HTTPException(status_code=404, detail=f"DOI could not be resolved: {payload.doi}")

    indexed_chunks = 0
    if payload.vectorize and paper.download_status == "downloaded" and paper.pdf_uri:
        pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(db))
        indexed_chunks = pipeline.index_pdf(
            paper_id=paper.paper_id,
            pdf_path=paper.pdf_uri,
            metadata={"publisher": paper.publisher, "doi": paper.doi},
        )
        repo = PaperRepository(db)
        db_paper = repo.get_by_paper_id(paper.paper_id)
        if db_paper is not None:
            db_paper.vector_status = "indexed" if indexed_chunks > 0 else "failed"
            paper.vector_status = db_paper.vector_status

    return IngestDOIResponse(
        paper=PaperResponse.model_validate(paper.model_dump()),
        indexed_chunks=indexed_chunks,
    )


@router.post("/papers/collect", response_model=CollectPapersResponse)
def collect_papers(
    payload: CollectPapersRequest,
    db: Annotated[Session, Depends(get_db)],
) -> CollectPapersResponse:
    repo = PaperRepository(db)
    pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(db)) if payload.vectorize else None

    def _on_saved(paper) -> None:
        if pipeline is not None and paper.download_status == "downloaded" and paper.pdf_uri:
            chunks = pipeline.index_pdf(
                paper_id=paper.paper_id,
                pdf_path=paper.pdf_uri,
                metadata={"publisher": paper.publisher, "doi": paper.doi},
            )
            db_paper = repo.get_by_paper_id(paper.paper_id)
            if db_paper is not None:
                db_paper.vector_status = "indexed" if chunks > 0 else "failed"

    bot = OpenAccessCollectorBot(
        output_dir=os.getenv("RALY_PDF_DIR", "data/pdfs"),
        paper_repo=repo,
        on_paper_saved=_on_saved if payload.vectorize else None,
    )
    try:
        summary = bot.collect_open_access_corpus(
            target_count=payload.target_count,
            publishers=payload.publishers,
            query=payload.query,
            download_pdfs=payload.download_pdfs,
        )
    finally:
        bot.close()

    return CollectPapersResponse(
        job_id=summary.job_id,
        target_count=summary.target_count,
        collected_count=summary.collected_count,
        downloaded_count=summary.downloaded_count,
        skipped_count=summary.skipped_count,
        failed_count=summary.failed_count,
        per_publisher=summary.per_publisher,
    )


@router.get("/jobs/{job_id}", response_model=IngestionJobResponse)
def get_job(job_id: str, db: Annotated[Session, Depends(get_db)]) -> IngestionJobResponse:
    repo = PaperRepository(db)
    job = repo.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return IngestionJobResponse.model_validate(job)
