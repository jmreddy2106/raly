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
        assert rubric["free_page_allowance"] is None
        assert rubric["dimensions"]["methodology"]["suggested_weight"] == 0.25
        assert rubric["dimensions"]["novelty"]["suggested_weight"] == 0.25
        assert len(rubric["descriptive_bands"]) == 5

        q_resp = client.get("/api/v1/reviews/questionnaire")
        assert q_resp.status_code == 200
        assert len(q_resp.json()["questions"]) == 12

        llm_resp = client.get("/api/v1/reviews/llm-models")
        assert llm_resp.status_code == 200
        models = llm_resp.json()["models"]
        assert any(m["id"] == "heuristic:default" for m in models)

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
        assert review["analyzed_pages"] == 6
        assert review["billable_pages"] == 0
        assert review["suggested_decision"] in {"accept", "minor_revision", "major_revision", "reject"}
        assert len(review["question_responses"]) == 12
        assert review["domain_context"] is not None
        assert review["domain_context"]["domain_id"] == "ai_ml"

        domains_resp = client.get("/api/v1/reviews/domains")
        assert domains_resp.status_code == 200
        domain_ids = {d["id"] for d in domains_resp.json()["domains"]}
        assert {"auto", "ai_ml", "biomedical", "systems", "social_hci", "general"} <= domain_ids

        doc_types_resp = client.get("/api/v1/reviews/document-types")
        assert doc_types_resp.status_code == 200
        doc_types = doc_types_resp.json()["document_types"]
        assert doc_types[0]["id"] == "research_paper"
        assert doc_types[0]["is_default"] is True
        assert {"research_paper", "term_paper", "thesis", "auto"} <= {d["id"] for d in doc_types}
        assert review["document_type_context"] is not None
        assert review["document_type_context"]["effective_type"] == "research_paper"

        term_resp = client.post(
            "/api/v1/reviews/analyze-text",
            json={
                "paper_id": "term-essay-1",
                "text": (
                    "Term paper coursework submitted to Professor Kim. "
                    "Introduction: We examine cloud governance. "
                    "Literature Review: Prior essays discuss compliance (Lee, 2024). "
                    "Conclusion: Governance requires audits. References: Lee 2024."
                ),
                "total_pages": 3,
                "check_similarity": False,
                "document_type": "term_paper",
            },
        )
        assert term_resp.status_code == 200
        assert term_resp.json()["document_type_context"]["effective_type"] == "term_paper"
        assert term_resp.json()["document_type_context"]["detected_type"] == "term_paper"

        decision_resp = client.post(
            f"/api/v1/reviews/{review['review_id']}/decision",
            json={
                "decision": "minor_revision",
                "notes": "Add ablation table.",
                "author_email": "author@university.edu",
                "paper_title": "Sample Paper",
                "send_email": True,
            },
        )
        assert decision_resp.status_code == 200
        dec_data = decision_resp.json()
        assert dec_data["editor_decision"] == "minor_revision"
        assert dec_data["editor_notes"] == "Add ablation table."
        assert dec_data["email_notification"]["status"] == "logged"
        assert dec_data["email_notification"]["to"] == "author@university.edu"

        pdf_report_resp = client.get(f"/api/v1/reviews/{review['review_id']}/report.pdf")
        assert pdf_report_resp.status_code == 200
        assert pdf_report_resp.headers["content-type"] == "application/pdf"
        assert pdf_report_resp.content.startswith(b"%PDF-")

        get_resp = client.get(f"/api/v1/reviews/{review['review_id']}")
        assert get_resp.status_code == 200
        assert get_resp.json()["paper_id"] == "doi:10.3390/demo1"
        assert get_resp.json()["domain_context"]["domain_id"] == "ai_ml"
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

        # Non-research paper text/file must be rejected with HTTP 400
        non_research_resp = client.post(
            "/api/v1/reviews/analyze-text",
            json={
                "paper_id": "grocery-list",
                "text": "Milk, eggs, bread, coffee beans, olive oil, and apples from the market.",
                "total_pages": 1,
                "check_similarity": False,
            },
        )
        assert non_research_resp.status_code == 400
        assert "research paper" in non_research_resp.json()["detail"].lower()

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

        # Image-only PDF (embedded image with no selectable text) must be rejected with HTTP 400
        from fpdf import FPDF
        from PIL import Image

        img_buf = io.BytesIO()
        Image.new("RGB", (240, 180), color=(245, 245, 245)).save(img_buf, format="PDF")
        img_pdf_bytes = img_buf.getvalue()

        for endpoint in ("/api/v1/reviews/analyze-pdf", "/api/v1/reviews/analyze-document"):
            img_resp = client.post(
                endpoint,
                data={"paper_id": "scanned-img-1", "paid_access": "false", "check_similarity": "false"},
                files={"file": ("scanned.pdf", img_pdf_bytes, "application/pdf")},
            )
            assert img_resp.status_code == 400
            assert "image" in img_resp.json()["detail"].lower()

        # Text-based PDF that ALSO contains an embedded figure/image must still be accepted
        png_buf = io.BytesIO()
        Image.new("RGB", (120, 80), color=(37, 99, 235)).save(png_buf, format="PNG")
        png_buf.seek(0)
        mixed_pdf = FPDF()
        mixed_pdf.add_page()
        mixed_pdf.set_font("Helvetica", size=11)
        mixed_pdf.multi_cell(
            0,
            6,
            "Abstract: We propose a novel approach.\n"
            "Introduction: Background and citations [1].\n"
            "Literature Review: Prior work analysis.\n"
            "Methodology: Dataset benchmark and ablation.\n"
            "Results and Discussions: Table 1 shows 91.5% accuracy.\n"
            "References: [1] Doe 2025.",
        )
        mixed_pdf.image(png_buf, x=15, y=80, w=40)
        mixed_resp = client.post(
            "/api/v1/reviews/analyze-document",
            data={"paper_id": "mixed-fig-1", "paid_access": "false", "check_similarity": "false"},
            files={"file": ("with_figure.pdf", bytes(mixed_pdf.output()), "application/pdf")},
        )
        assert mixed_resp.status_code == 200
        assert mixed_resp.json()["paper_id"] == "mixed-fig-1"
    finally:
        app.dependency_overrides.clear()
