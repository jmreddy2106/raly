"""Tests for PDF text extraction, chunking, embeddings, and PgVectorStore."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfWriter

from packages.database.models.base import (
    create_db_engine,
    create_session_factory,
    init_database,
    session_scope,
)
from packages.database.repositories.paper_repository import PaperRepository
from services.search.embeddings.embedder import DeterministicHashEmbedder
from services.search.pipeline import PaperVectorizationPipeline
from services.search.vector_store.base import InMemoryVectorStore, VectorRecord
from services.search.vector_store.pgvector_store import PgVectorStore


def _create_minimal_pdf(path: Path) -> Path:
    """Create a valid minimal blank PDF and test pypdf pipeline with monkeypatched page text or real PDF."""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with path.open("wb") as fh:
        writer.write(fh)
    return path


def test_deterministic_embedder_similarity():
    embedder = DeterministicHashEmbedder()
    vecs = embedder.embed_texts(
        [
            "pgvector cosine similarity search in postgresql",
            "postgresql vector database cosine similarity",
            "organic chemistry synthesis of polymers",
        ]
    )
    assert len(vecs) == 3
    assert len(vecs[0]) == 384

    from services.search.vector_store.base import cosine_similarity

    sim_related = cosine_similarity(vecs[0], vecs[1])
    sim_unrelated = cosine_similarity(vecs[0], vecs[2])
    assert sim_related > sim_unrelated


def test_in_memory_and_pgvector_store_search():
    embedder = DeterministicHashEmbedder()
    mem_store = InMemoryVectorStore()

    texts = [
        "OpenAlex and Crossref provide open access paper metadata via REST APIs.",
        "arXiv preprints are distributed with non-exclusive open access licenses.",
    ]
    embs = embedder.embed_texts(texts)
    mem_store.upsert_chunks(
        [
            VectorRecord(
                id="c1",
                paper_id="doi:10.3390/1",
                chunk_index=0,
                content=texts[0],
                embedding=embs[0],
                metadata_json={"publisher": "mdpi"},
            ),
            VectorRecord(
                id="c2",
                paper_id="arxiv:2401.0001",
                chunk_index=0,
                content=texts[1],
                embedding=embs[1],
                metadata_json={"publisher": "arxiv"},
            ),
        ]
    )
    assert mem_store.count() == 2
    matches = mem_store.search(embedder.embed_query("Crossref metadata REST API"), top_k=1)
    assert len(matches) == 1
    assert matches[0].paper_id == "doi:10.3390/1"

    # Also verify PgVectorStore with SQLAlchemy session
    engine = create_db_engine("sqlite:///:memory:")
    init_database(engine)
    factory = create_session_factory(engine)
    with session_scope(factory) as session:
        repo = PaperRepository(session)
        repo.upsert_paper({"paper_id": "doi:10.3390/1", "title": "Paper 1", "publisher": "mdpi"})
        repo.upsert_paper({"paper_id": "arxiv:2401.0001", "title": "Paper 2", "publisher": "arxiv"})

        pg_store = PgVectorStore(session)
        pg_store.upsert_chunks(
            [
                VectorRecord(
                    id="c1",
                    paper_id="doi:10.3390/1",
                    chunk_index=0,
                    content=texts[0],
                    embedding=embs[0],
                ),
                VectorRecord(
                    id="c2",
                    paper_id="arxiv:2401.0001",
                    chunk_index=0,
                    content=texts[1],
                    embedding=embs[1],
                ),
            ]
        )
        assert pg_store.count() == 2
        pg_matches = pg_store.search(embedder.embed_query("arXiv preprints"), top_k=1, publisher="arxiv")
        assert len(pg_matches) == 1
        assert pg_matches[0].paper_id == "arxiv:2401.0001"


def test_pipeline_with_mocked_extractor(tmp_path: Path, monkeypatch):
    pdf_path = _create_minimal_pdf(tmp_path / "sample.pdf")

    from services.search import pipeline as pipeline_mod

    class FakePage:
        def __init__(self, page_number: int, text: str) -> None:
            self.page_number = page_number
            self.text = text

    monkeypatch.setattr(
        pipeline_mod._pdf_extractor,
        "extract_pages_from_pdf",
        lambda _: [
            FakePage(1, "Abstract We introduce Raly for open access paper indexing using pgvector."),
            FakePage(2, "Methodology Papers from arXiv MDPI Springer ACM and IEEE are normalized."),
        ],
    )

    store = InMemoryVectorStore()
    pipe = PaperVectorizationPipeline(vector_store=store)
    count = pipe.index_pdf(
        paper_id="doi:10.3390/sample",
        pdf_path=pdf_path,
        metadata={"publisher": "mdpi"},
    )
    assert count == 2
    results = pipe.semantic_search("pgvector open access indexing", top_k=1)
    assert len(results) == 1
    assert results[0].page_number == 1
