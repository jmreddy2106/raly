"""API contract tests for papers and semantic search endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient
from packages.database.models.base import (
    create_db_engine,
    create_session_factory,
    init_database,
)
from packages.database.repositories.paper_repository import PaperRepository
from services.search.embeddings.embedder import DeterministicHashEmbedder
from services.search.vector_store.base import VectorRecord
from services.search.vector_store.pgvector_store import PgVectorStore

from app.dependencies.database import get_db
from app.main import app


def _setup_test_client() -> TestClient:
    engine = create_db_engine("sqlite:///:memory:")
    init_database(engine)
    factory = create_session_factory(engine)

    with factory() as seed_session:
        repo = PaperRepository(seed_session)
        repo.upsert_paper(
            {
                "paper_id": "doi:10.3390/s23010001",
                "doi": "10.3390/s23010001",
                "title": "Open Access Sensors Study",
                "authors": ["Ashish Vaswani", "Noam Shazeer", "Niki Parmar"],
                "publication_year": 2024,
                "publisher": "mdpi",
                "is_open_access": True,
                "oa_status": "gold",
                "download_status": "downloaded",
                "vector_status": "indexed",
            }
        )
        embedder = DeterministicHashEmbedder()
        text = "Sensor calibration using deep neural networks and open access datasets."
        PgVectorStore(seed_session).upsert_chunks(
            [
                VectorRecord(
                    id="chunk-1",
                    paper_id="doi:10.3390/s23010001",
                    chunk_index=0,
                    content=text,
                    embedding=embedder.embed_query(text),
                    page_number=1,
                    section_name="Abstract",
                )
            ]
        )
        seed_session.commit()

    def override_get_db():
        session = factory()
        try:
            yield session
            session.commit()
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_papers_list_get_and_semantic_search():
    client = _setup_test_client()
    try:
        resp = client.get("/api/v1/papers")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["doi"] == "10.3390/s23010001"

        get_resp = client.get("/api/v1/papers/doi:10.3390/s23010001")
        assert get_resp.status_code == 200
        assert get_resp.json()["publisher"] == "mdpi"

        not_found = client.get("/api/v1/papers/doi:10.9999/missing")
        assert not_found.status_code == 404

        graph_resp = client.get("/api/v1/authors/graph", params={"q": "Vaswani", "depth": 1})
        assert graph_resp.status_code == 200
        graph = graph_resp.json()
        assert "Ashish Vaswani" in graph["matched_authors"]
        assert graph["stats"]["total_nodes"] == 3
        assert graph["stats"]["total_edges"] == 3

        status_resp = client.get("/api/v1/papers/collect/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["running"] is False

        stop_resp = client.post("/api/v1/papers/collect/stop")
        assert stop_resp.status_code == 200
        assert stop_resp.json()["running"] is False

        search_resp = client.post(
            "/api/v1/search/semantic",
            json={"query": "sensor calibration neural networks", "top_k": 5},
        )
        assert search_resp.status_code == 200
        matches = search_resp.json()["matches"]
        assert len(matches) == 1
        assert matches[0]["paper_id"] == "doi:10.3390/s23010001"
    finally:
        app.dependency_overrides.clear()
