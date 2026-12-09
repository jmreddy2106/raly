"""End-to-end PDF -> Chunk -> Embed -> VectorStore (pgvector) pipeline."""

from __future__ import annotations

import importlib.util
import sys
import uuid
from pathlib import Path
from typing import Any

from services.search.embeddings.embedder import EmbeddingProvider, get_default_embedder
from services.search.vector_store.base import (
    SearchMatch,
    VectorRecord,
    VectorStoreBackend,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_module(module_name: str, file_path: Path) -> Any:
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module {module_name} from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_pdf_extractor = _load_module(
    "raly_pdf_extractor",
    _REPO_ROOT / "services" / "document-processing" / "extraction" / "pdf_extractor.py",
)
_text_chunker = _load_module(
    "raly_text_chunker",
    _REPO_ROOT / "services" / "document-processing" / "chunking" / "text_chunker.py",
)


class PaperVectorizationPipeline:
    """Extracts text from local PDFs, chunks it, embeds chunks, and stores vectors."""

    def __init__(
        self,
        vector_store: VectorStoreBackend,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.vector_store = vector_store
        self.embedder = embedder or get_default_embedder()

    def index_pdf(
        self,
        *,
        paper_id: str,
        pdf_path: str | Path,
        metadata: dict[str, Any] | None = None,
        chunk_words: int = 180,
        overlap_words: int = 30,
    ) -> int:
        """Extract PDF pages, chunk, embed, and upsert into the vector store."""
        pages = _pdf_extractor.extract_pages_from_pdf(pdf_path)
        chunks = _text_chunker.chunk_pages(
            pages,
            chunk_words=chunk_words,
            overlap_words=overlap_words,
        )
        if not chunks:
            return 0

        embeddings = self.embedder.embed_texts([c.content for c in chunks])
        base_meta = dict(metadata or {})

        records = [
            VectorRecord(
                id=f"{paper_id}#chunk:{c.chunk_index}:{uuid.uuid4().hex[:8]}",
                paper_id=paper_id,
                chunk_index=c.chunk_index,
                content=c.content,
                embedding=emb,
                page_number=c.page_number,
                section_name=c.section_name,
                token_count=c.token_count,
                metadata_json=base_meta,
            )
            for c, emb in zip(chunks, embeddings)
        ]
        return self.vector_store.upsert_chunks(records)

    def semantic_search(
        self,
        query: str,
        *,
        top_k: int = 10,
        publisher: str | None = None,
        paper_id: str | None = None,
    ) -> list[SearchMatch]:
        """Embed a query string and search the configured vector store."""
        query_vec = self.embedder.embed_query(query)
        return self.vector_store.search(
            query_vec,
            top_k=top_k,
            publisher=publisher,
            paper_id=paper_id,
        )
