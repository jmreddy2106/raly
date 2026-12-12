"""API tests for multi-format document extraction and upload endpoints."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient
from packages.database.models.base import (
    create_db_engine,
    create_session_factory,
    init_database,
)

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


def _build_minimal_docx(paragraph_text: str) -> bytes:
    buf = io.BytesIO()
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        f"<w:p><w:r><w:t>{paragraph_text}</w:t></w:r></w:p>"
        "</w:body>"
        "</w:document>"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
    return buf.getvalue()


def test_supported_formats_endpoint():
    client = _setup_client()
    try:
        resp = client.get("/api/v1/reviews/supported-formats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["formats"] == sorted(
            [".pdf", ".md", ".txt", ".doc", ".docx", ".rtf", ".tex", ".html", ".htm"]
        )
    finally:
        app.dependency_overrides.clear()


def test_analyze_document_multiformat_uploads():
    client = _setup_client()
    try:
        # 1. Markdown (.md)
        md_bytes = (
            b"# Novel Research Paper\n\n"
            b"## Abstract\nWe propose a novel method compared against prior work [1].\n\n"
            b"## Methodology\nDataset, baseline, accuracy, and ablation study.\n"
        )
        md_resp = client.post(
            "/api/v1/reviews/analyze-document",
            data={"paper_id": "doc-md-1", "paid_access": "false", "check_similarity": "false"},
            files={"file": ("paper.md", md_bytes, "text/markdown")},
        )
        assert md_resp.status_code == 200
        md_data = md_resp.json()
        assert md_data["status"] == "completed"
        assert md_data["paper_id"] == "doc-md-1"
        assert md_data["total_pages"] == 1
        assert md_data["analyzed_pages"] == 1
        assert 0 <= md_data["overall_score"] <= 100

        # 2. Plain text (.txt) with >900 words -> 3 virtual pages, metered to 2 free pages
        txt_words = " ".join(["methodology baseline evaluation dataset accuracy"] * 190)
        txt_resp = client.post(
            "/api/v1/reviews/analyze-document",
            data={"paper_id": "doc-txt-1", "paid_access": "false", "check_similarity": "false"},
            files={"file": ("manuscript.txt", txt_words.encode("utf-8"), "text/plain")},
        )
        assert txt_resp.status_code == 200
        txt_data = txt_resp.json()
        assert txt_data["total_pages"] == 3
        assert txt_data["analyzed_pages"] == 3
        assert txt_data["free_pages_used"] == 3
        assert txt_data["billable_pages"] == 0

        # 3. Rich Text Format (.rtf)
        rtf_bytes = (
            rb"{\rtf1\ansi\deff0 {\fonttbl{\f0 Times New Roman;}}"
            rb"Abstract: We propose a novel method. \par "
            rb"Methodology: Dataset and baseline evaluation with 91.2% accuracy.}"
        )
        rtf_resp = client.post(
            "/api/v1/reviews/analyze-document",
            data={"paper_id": "doc-rtf-1", "paid_access": "false", "check_similarity": "false"},
            files={"file": ("paper.rtf", rtf_bytes, "application/rtf")},
        )
        assert rtf_resp.status_code == 200
        assert rtf_resp.json()["status"] == "completed"

        # 4. Word (.docx)
        docx_bytes = _build_minimal_docx(
            "Abstract: We propose a novel method. Methodology includes dataset and baseline ablation."
        )
        docx_resp = client.post(
            "/api/v1/reviews/analyze-document",
            data={"paper_id": "doc-docx-1", "paid_access": "false", "check_similarity": "false"},
            files={
                "file": (
                    "paper.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert docx_resp.status_code == 200
        assert docx_resp.json()["status"] == "completed"

        # 5. Legacy Word (.doc)
        doc_bytes = (
            b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
            + b"\x00" * 16
            + b"Abstract: Binary doc manuscript with methodology, dataset, and baseline results."
        )
        doc_resp = client.post(
            "/api/v1/reviews/analyze-document",
            data={"paper_id": "doc-doc-1", "paid_access": "false", "check_similarity": "false"},
            files={"file": ("paper.doc", doc_bytes, "application/msword")},
        )
        assert doc_resp.status_code == 200
        assert doc_resp.json()["status"] == "completed"

        # 6. Unsupported (.exe) -> HTTP 400
        exe_resp = client.post(
            "/api/v1/reviews/analyze-document",
            files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        )
        assert exe_resp.status_code == 400
    finally:
        app.dependency_overrides.clear()
