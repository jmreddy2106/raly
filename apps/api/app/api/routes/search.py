"""Semantic vector search route backed by pgvector (VectorStoreBackend)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from services.search.pipeline import PaperVectorizationPipeline
from services.search.vector_store.pgvector_store import PgVectorStore
from sqlalchemy.orm import Session

from app.dependencies.database import get_db
from app.schemas.paper import (
    SearchMatchResponse,
    SemanticSearchRequest,
    SemanticSearchResponse,
)

router = APIRouter(prefix="/api/v1/search", tags=["search"])


@router.post("/semantic", response_model=SemanticSearchResponse)
def semantic_search(
    payload: SemanticSearchRequest,
    db: Annotated[Session, Depends(get_db)],
) -> SemanticSearchResponse:
    pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(db))
    matches = pipeline.semantic_search(
        payload.query,
        top_k=payload.top_k,
        publisher=payload.publisher,
        paper_id=payload.paper_id,
    )
    return SemanticSearchResponse(
        query=payload.query,
        matches=[
            SearchMatchResponse(
                chunk_id=m.chunk_id,
                paper_id=m.paper_id,
                chunk_index=m.chunk_index,
                content=m.content,
                score=m.score,
                page_number=m.page_number,
                section_name=m.section_name,
                metadata_json=m.metadata_json,
            )
            for m in matches
        ],
    )
