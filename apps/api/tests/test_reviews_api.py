"""API tests for paper quality review, PDF upload analysis, and SaaS scoring rubric."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from packages.database.models.base import (
    create_db_engine,
    create_session_factory,
    init_database,
)
from pypdf import PdfWriter

from app.dependencies.database import get_db
from app.main import app


def _setup_client() -> TestClient:
    engine = create_db_engine("sqlite:///:memory:")
    init_database(engine)
    factory = create_session_factory(engine)

    def override_get_db():
        session = factory()
        try:
            yield session
            session.commit()
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_reviews_rubric_text_and_pdf_endpoints():
    client = _setup_client()
    try:
        rubric_resp = client.get("/api/v1/reviews/rubric")
        assert rubric_resp.status_code == 200
        rubric = rubric_resp.json()
        assert rubric["free_page_allowance"] == 2
        assert rubric["dimensions"]["methodology"]["suggested_weight"] == 0.25
        assert rubric["dimensions"]["novelty"]["suggested_weight"] == 0.25
        assert len(rubric["descriptive_bands"]) == 5

        q_resp = client.get("/api/v1/reviews/questionnaire")
        assert q_resp.status_code == 200
        assert len(q_resp.json()["questions"]) == 12

        analyze_resp = client.post(
            "/api/v1/reviews/analyze-text",
            json={
                "paper_id": "doi:10.3390/demo1",
                "text": (
                    "Abstract We propose a novel method compared against prior work [1]. "
                    "Introduction Related Work Methodology Dataset baseline accuracy ablation limitations. "
                    "Results Table 1 shows 90.5% accuracy. Code is available at https://github.com/demo/repo. "
                    "Conclusion References [1] Demo 2025 10.3390/demo1."
                ),
                "total_pages": 6,
                "paid_access": False,
                "check_similarity": True,
            },
        )
        assert analyze_resp.status_code == 200
        review = analyze_resp.json()
        assert review["status"] == "completed"
        assert 0 <= review["overall_score"] <= 100
        assert review["analyzed_pages"] == 2
        assert review["billable_pages"] == 4
        assert len(review["question_responses"]) == 12

        get_resp = client.get(f"/api/v1/reviews/{review['review_id']}")
        assert get_resp.status_code == 200
        assert get_resp.json()["paper_id"] == "doi:10.3390/demo1"
        assert len(get_resp.json()["question_responses"]) == 12

        list_resp = client.get("/api/v1/reviews/paper/doi:10.3390/demo1")
        assert list_resp.status_code == 200
        assert len(list_resp.json()) == 1

        # Test invalid PDF upload returns 400
        bad_pdf_resp = client.post(
            "/api/v1/reviews/analyze-pdf",
            files={"file": ("bad.pdf", b"not a pdf", "application/pdf")},
        )
        assert bad_pdf_resp.status_code == 400

        # Test valid minimal PDF upload
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        buf = io.BytesIO()
        writer.write(buf)
        good_pdf_resp = client.post(
            "/api/v1/reviews/analyze-pdf",
            data={"paper_id": "uploaded-1", "paid_access": "false"},
            files={"file": ("sample.pdf", buf.getvalue(), "application/pdf")},
        )
        assert good_pdf_resp.status_code == 200
        assert good_pdf_resp.json()["paper_id"] == "uploaded-1"
    finally:
        app.dependency_overrides.clear()
