"""Abstract vector store backend interface (extensible to pgvector, Redis, Qdrant, etc.)."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class VectorRecord:
    """A chunk record with its embedding vector to store in a vector backend."""

    id: str
    paper_id: str
    chunk_index: int
    content: str
    embedding: list[float]
    page_number: int | None = None
    section_name: str | None = None
    token_count: int = 0
    metadata_json: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SearchMatch:
    """A ranked vector similarity search result."""

    chunk_id: str
    paper_id: str
    chunk_index: int
    content: str
    score: float
    page_number: int | None = None
    section_name: str | None = None
    metadata_json: dict[str, Any] = field(default_factory=dict)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorStoreBackend(ABC):
    """
    Backend-agnostic vector store contract.

    Currently implemented by PgVectorStore (PostgreSQL + pgvector) and InMemoryVectorStore.
    Future adapters (Redis Vector Search, Qdrant, OpenSearch) implement this same interface.
    """

    @abstractmethod
    def upsert_chunks(self, records: list[VectorRecord]) -> int:
        """Insert or update vector records and return count upserted."""

    @abstractmethod
    def search(
        self,
        query_embedding: list[float],
        *,
        top_k: int = 10,
        publisher: str | None = None,
        paper_id: str | None = None,
    ) -> list[SearchMatch]:
        """Return top_k most similar chunks ordered by descending similarity score."""

    @abstractmethod
    def delete_by_paper_id(self, paper_id: str) -> int:
        """Delete all vectors belonging to a paper_id."""

    @abstractmethod
    def count(self) -> int:
        """Return total number of stored chunk vectors."""


class InMemoryVectorStore(VectorStoreBackend):
    """In-memory vector store for unit testing and lightweight prototyping."""

    def __init__(self) -> None:
        self._records: dict[str, VectorRecord] = {}

    def upsert_chunks(self, records: list[VectorRecord]) -> int:
        for rec in records:
            self._records[rec.id] = rec
        return len(records)

    def search(
        self,
        query_embedding: list[float],
        *,
        top_k: int = 10,
        publisher: str | None = None,
        paper_id: str | None = None,
    ) -> list[SearchMatch]:
        matches: list[SearchMatch] = []
        for rec in self._records.values():
            if paper_id and rec.paper_id != paper_id:
                continue
            if publisher and (rec.metadata_json.get("publisher") or "").lower() != publisher.lower():
                continue
            score = cosine_similarity(query_embedding, rec.embedding)
            matches.append(
                SearchMatch(
                    chunk_id=rec.id,
                    paper_id=rec.paper_id,
                    chunk_index=rec.chunk_index,
                    content=rec.content,
                    score=score,
                    page_number=rec.page_number,
                    section_name=rec.section_name,
                    metadata_json=rec.metadata_json,
                )
            )
        matches.sort(key=lambda m: m.score, reverse=True)
        return matches[:top_k]

    def delete_by_paper_id(self, paper_id: str) -> int:
        keys = [k for k, v in self._records.items() if v.paper_id == paper_id]
        for k in keys:
            del self._records[k]
        return len(keys)

    def count(self) -> int:
        return len(self._records)
