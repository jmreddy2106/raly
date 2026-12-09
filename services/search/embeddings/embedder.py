"""Pluggable text embedding providers for Raly semantic search."""

from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

from packages.database.models.paper import DEFAULT_EMBEDDING_DIM

TOKEN_PATTERN = re.compile(r"[a-z0-9]{2,}")


class EmbeddingProvider(ABC):
    """Abstract interface for text embedding models."""

    dimension: int

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate L2-normalized embedding vectors for a batch of texts."""

    def embed_query(self, query: str) -> list[float]:
        """Generate an embedding vector for a single search query."""
        return self.embed_texts([query])[0]


class DeterministicHashEmbedder(EmbeddingProvider):
    """
    Lightweight, zero-dependency 384-dim feature-hashing embedder.

    Produces L2-normalized dense vectors suitable for pgvector cosine similarity
    in local/CI environments without requiring heavy model downloads.
    """

    def __init__(self, dimension: int = DEFAULT_EMBEDDING_DIM) -> None:
        self.dimension = dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dimension
            tokens = TOKEN_PATTERN.findall(text.lower())
            # Include unigrams and bigrams for richer semantic overlap
            features = tokens + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
            for feat in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dimension
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += sign

            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0.0:
                vec = [v / norm for v in vec]
            vectors.append(vec)
        return vectors


class SentenceTransformerEmbedder(EmbeddingProvider):
    """Optional SentenceTransformers embedding provider (e.g. all-MiniLM-L6-v2)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", dimension: int = DEFAULT_EMBEDDING_DIM) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "sentence-transformers is not installed. Use DeterministicHashEmbedder or install sentence-transformers."
            ) from exc
        self.model = SentenceTransformer(model_name)
        self.dimension = dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return [emb.tolist() for emb in embeddings]


def get_default_embedder() -> EmbeddingProvider:
    """Return SentenceTransformerEmbedder if available, else DeterministicHashEmbedder."""
    try:
        return SentenceTransformerEmbedder()
    except ImportError:
        return DeterministicHashEmbedder()
