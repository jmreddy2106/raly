"""PostgreSQL + pgvector implementation of VectorStoreBackend."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from packages.database.models.paper import Paper, PaperChunk
from services.search.vector_store.base import (
    SearchMatch,
    VectorRecord,
    VectorStoreBackend,
    cosine_similarity,
)


class PgVectorStore(VectorStoreBackend):
    """Stores and queries paper chunk embeddings in PostgreSQL via pgvector."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert_chunks(self, records: list[VectorRecord]) -> int:
        if not records:
            return 0
        paper_ids = {r.paper_id for r in records}
        for pid in paper_ids:
            self.session.execute(delete(PaperChunk).where(PaperChunk.paper_id == pid))

        for rec in records:
            self.session.add(
                PaperChunk(
                    id=rec.id,
                    paper_id=rec.paper_id,
                    chunk_index=rec.chunk_index,
                    section_name=rec.section_name,
                    page_number=rec.page_number,
                    content=rec.content.replace("\x00", ""),
                    token_count=rec.token_count,
                    embedding=rec.embedding,
                    metadata_json=rec.metadata_json,
                )
            )
        self.session.flush()
        return len(records)

    def search(
        self,
        query_embedding: list[float],
        *,
        top_k: int = 10,
        publisher: str | None = None,
        paper_id: str | None = None,
    ) -> list[SearchMatch]:
        dialect_name = self.session.bind.dialect.name if self.session.bind else "postgresql"

        if dialect_name == "postgresql":
            distance_expr = PaperChunk.embedding.cosine_distance(query_embedding)
            stmt = select(PaperChunk, (1.0 - distance_expr).label("score")).order_by(distance_expr)
            if publisher:
                stmt = stmt.join(Paper, Paper.paper_id == PaperChunk.paper_id).where(
                    Paper.publisher == publisher.lower()
                )
            if paper_id:
                stmt = stmt.where(PaperChunk.paper_id == paper_id)
            stmt = stmt.limit(top_k)
            rows = self.session.execute(stmt).all()
            return [
                SearchMatch(
                    chunk_id=chunk.id,
                    paper_id=chunk.paper_id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    score=float(score),
                    page_number=chunk.page_number,
                    section_name=chunk.section_name,
                    metadata_json=chunk.metadata_json,
                )
                for chunk, score in rows
            ]

        # SQLite fallback for local/CI tests without live PostgreSQL
        stmt = select(PaperChunk)
        if publisher:
            stmt = stmt.join(Paper, Paper.paper_id == PaperChunk.paper_id).where(
                Paper.publisher == publisher.lower()
            )
        if paper_id:
            stmt = stmt.where(PaperChunk.paper_id == paper_id)
        chunks = list(self.session.scalars(stmt).all())
        matches = [
            SearchMatch(
                chunk_id=c.id,
                paper_id=c.paper_id,
                chunk_index=c.chunk_index,
                content=c.content,
                score=cosine_similarity(query_embedding, list(c.embedding)),
                page_number=c.page_number,
                section_name=c.section_name,
                metadata_json=c.metadata_json,
            )
            for c in chunks
        ]
        matches.sort(key=lambda m: m.score, reverse=True)
        return matches[:top_k]

    def delete_by_paper_id(self, paper_id: str) -> int:
        res = self.session.execute(delete(PaperChunk).where(PaperChunk.paper_id == paper_id))
        self.session.flush()
        return int(res.rowcount or 0)

    def count(self) -> int:
        return int(self.session.scalar(select(func.count(PaperChunk.id))) or 0)
