"""Tests for metadata extraction, OA license policy, PDF downloader, and collector bot."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from services.ingestion.bot.collector import OpenAccessCollectorBot
from services.ingestion.connectors.arxiv import ArxivConnector, parse_arxiv_feed
from services.ingestion.connectors.crossref import CrossrefConnector
from services.ingestion.connectors.openalex import OpenAlexConnector
from services.ingestion.downloader.pdf_downloader import PermittedPDFDownloader
from services.ingestion.metadata.normalizer import (
    NormalizedPaper,
    infer_publisher,
    is_pdf_download_permitted,
    normalize_openalex_work,
)

SAMPLE_PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def test_publisher_inference():
    assert infer_publisher(doi="10.3390/s23010001") == "mdpi"
    assert infer_publisher(doi="10.1007/s10994-023-01234-5") == "springer"
    assert infer_publisher(doi="10.1145/3580305.3599123") == "acm"
    assert infer_publisher(doi="10.1109/TPAMI.2023.12345") == "ieee"
    assert infer_publisher(doi="10.48550/arXiv.2401.00001") == "arxiv"


def test_oa_license_policy():
    oa_paper = NormalizedPaper(
        paper_id="doi:10.3390/s23010001",
        title="Open Sensors",
        is_open_access=True,
        oa_status="gold",
        license="cc-by",
        pdf_url="https://www.mdpi.com/example/pdf",
    )
    assert is_pdf_download_permitted(oa_paper) == (True, "permitted")

    closed_paper = NormalizedPaper(
        paper_id="doi:10.1109/closed.1",
        title="Closed Paper",
        is_open_access=False,
        oa_status="closed",
        pdf_url="https://ieeexplore.ieee.org/stamp/stamp.jsp?tp=&arnumber=1",
    )
    assert is_pdf_download_permitted(closed_paper) == (False, "skipped_not_oa")

    restricted_paper = NormalizedPaper(
        paper_id="doi:10.1007/restricted.1",
        title="Restricted License",
        is_open_access=True,
        oa_status="bronze",
        license="all-rights-reserved",
        pdf_url="https://link.springer.com/content/pdf/10.1007/restricted.pdf",
    )
    assert is_pdf_download_permitted(restricted_paper) == (False, "skipped_license")


def test_openalex_normalization_and_abstract_reconstruction():
    work = {
        "id": "https://openalex.org/W123456",
        "doi": "https://doi.org/10.3390/s23010001",
        "title": "Deep Learning for Literature Review",
        "publication_year": 2024,
        "publication_date": "2024-02-15",
        "abstract_inverted_index": {
            "We": [0],
            "present": [1],
            "Raly": [2],
            "platform.": [3],
        },
        "authorships": [
            {
                "author": {"display_name": "Alice Smith"},
                "institutions": [{"display_name": "MIT"}],
            }
        ],
        "primary_location": {
            "source": {"display_name": "Sensors", "host_organization_name": "MDPI"},
        },
        "open_access": {"is_oa": True, "oa_status": "gold"},
        "best_oa_location": {
            "pdf_url": "https://www.mdpi.com/1424-8220/23/1/1/pdf",
            "license": "cc-by",
        },
    }
    paper = normalize_openalex_work(work)
    assert paper.doi == "10.3390/s23010001"
    assert paper.publisher == "mdpi"
    assert paper.abstract == "We present Raly platform."
    assert paper.authors == ["Alice Smith"]
    assert paper.affiliations == ["MIT"]
    assert paper.is_open_access is True


def test_arxiv_feed_parsing():
    xml_data = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2401.12345v1</id>
        <published>2024-01-22T00:00:00Z</published>
        <title>Vector Search at Scale</title>
        <summary>Efficient pgvector indexing.</summary>
        <author><name>Bob Jones</name></author>
        <link title="pdf" href="https://arxiv.org/pdf/2401.12345v1.pdf" type="application/pdf"/>
      </entry>
    </feed>"""
    papers = parse_arxiv_feed(xml_data)
    assert len(papers) == 1
    assert papers[0].arxiv_id == "2401.12345v1"
    assert papers[0].publisher == "arxiv"
    assert papers[0].is_open_access is True
    assert papers[0].pdf_url == "https://arxiv.org/pdf/2401.12345v1.pdf"


def test_permitted_pdf_downloader_and_paywall_rejection(tmp_path: Path):
    def handler(request: httpx.Request) -> httpx.Response:
        if "valid.pdf" in str(request.url):
            return httpx.Response(200, content=SAMPLE_PDF_BYTES, headers={"content-type": "application/pdf"})
        return httpx.Response(200, content=b"<html>Paywall</html>", headers={"content-type": "text/html"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    downloader = PermittedPDFDownloader(output_dir=tmp_path, client=client, min_domain_interval=0.0)

    valid_paper = NormalizedPaper(
        paper_id="doi:10.3390/s23010001",
        title="Valid OA Paper",
        doi="10.3390/s23010001",
        publisher="mdpi",
        publication_year=2024,
        is_open_access=True,
        oa_status="gold",
        license="cc-by",
        pdf_url="https://example.org/valid.pdf",
    )
    res = downloader.download(valid_paper)
    assert res.download_status == "downloaded"
    assert res.pdf_uri is not None
    assert Path(res.pdf_uri).exists()
    assert res.pdf_size_bytes == len(SAMPLE_PDF_BYTES)

    html_paper = NormalizedPaper(
        paper_id="doi:10.1145/html.1",
        title="HTML Paywall Response",
        doi="10.1145/html.1",
        publisher="acm",
        publication_year=2024,
        is_open_access=True,
        oa_status="hybrid",
        license="cc-by",
        pdf_url="https://example.org/paywall",
    )
    res_html = downloader.download(html_paper)
    assert res_html.download_status == "failed"
    assert res_html.pdf_uri is None

    closed_paper = NormalizedPaper(
        paper_id="doi:10.1109/closed.2",
        title="Closed",
        doi="10.1109/closed.2",
        publisher="ieee",
        is_open_access=False,
        oa_status="closed",
        pdf_url="https://example.org/valid.pdf",
    )
    res_closed = downloader.download(closed_paper)
    assert res_closed.download_status == "skipped_not_oa"
    assert res_closed.pdf_uri is None


def test_collector_bot_by_doi_and_corpus(tmp_path: Path):
    def oa_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "/works/https://doi.org/10.3390/s23010001" in url:
            return httpx.Response(
                200,
                json={
                    "id": "https://openalex.org/W1",
                    "doi": "https://doi.org/10.3390/s23010001",
                    "title": "MDPI OA Paper",
                    "publication_year": 2024,
                    "open_access": {"is_oa": True, "oa_status": "gold"},
                    "best_oa_location": {"pdf_url": "https://example.org/mdpi.pdf", "license": "cc-by"},
                },
            )
        return httpx.Response(404)

    def cr_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    def pdf_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=SAMPLE_PDF_BYTES)

    openalex = OpenAlexConnector(
        client=httpx.Client(base_url="https://api.openalex.org", transport=httpx.MockTransport(oa_handler)),
        min_interval_seconds=0.0,
    )
    crossref = CrossrefConnector(
        client=httpx.Client(base_url="https://api.crossref.org", transport=httpx.MockTransport(cr_handler)),
        min_interval_seconds=0.0,
    )
    arxiv = ArxivConnector(
        client=httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text="<feed xmlns='http://www.w3.org/2005/Atom'/>"))),
        min_interval_seconds=0.0,
    )
    downloader = PermittedPDFDownloader(
        output_dir=tmp_path,
        client=httpx.Client(transport=httpx.MockTransport(pdf_handler)),
        min_domain_interval=0.0,
    )

    bot = OpenAccessCollectorBot(
        output_dir=tmp_path,
        openalex=openalex,
        crossref=crossref,
        arxiv=arxiv,
        downloader=downloader,
    )
    summary = bot.collect_from_doi_list(["10.3390/s23010001", "10.3390/s23010001"])
    assert summary.collected_count == 1
    assert summary.downloaded_count == 1
    assert summary.per_publisher == {"mdpi": 1}

    metadata_lines = (tmp_path / "metadata.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(metadata_lines) == 1
    record = json.loads(metadata_lines[0])
    assert record["doi"] == "10.3390/s23010001"
    assert record["download_status"] == "downloaded"
