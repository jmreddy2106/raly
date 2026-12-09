"""arXiv Atom API connector for open-access preprints."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from services.ingestion.metadata.normalizer import (
    NormalizedPaper,
    normalize_arxiv_entry,
)

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def parse_arxiv_feed(xml_text: str) -> list[NormalizedPaper]:
    """Parse an arXiv Atom XML response into NormalizedPaper objects."""
    root = ET.fromstring(xml_text)
    papers: list[NormalizedPaper] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        id_url = (entry.findtext("atom:id", default="", namespaces=ATOM_NS) or "").strip()
        arxiv_id = id_url.rsplit("/abs/", 1)[-1] if "/abs/" in id_url else id_url.rsplit("/", 1)[-1]
        # Strip version suffix like v1 for canonical ID if needed, keep exact for PDF
        canonical_id = arxiv_id

        title = entry.findtext("atom:title", default="Untitled", namespaces=ATOM_NS)
        abstract = entry.findtext("atom:summary", default="", namespaces=ATOM_NS)
        published = entry.findtext("atom:published", default="", namespaces=ATOM_NS)
        doi = entry.findtext("arxiv:doi", default="", namespaces=ATOM_NS) or None
        journal_ref = entry.findtext("arxiv:journal_ref", default="", namespaces=ATOM_NS) or None

        authors = [
            (a.findtext("atom:name", default="", namespaces=ATOM_NS) or "").strip()
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        authors = [a for a in authors if a]

        categories = [
            cat.attrib.get("term", "")
            for cat in entry.findall("atom:category", ATOM_NS)
            if cat.attrib.get("term")
        ]

        pdf_url: str | None = None
        for link in entry.findall("atom:link", ATOM_NS):
            if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
                pdf_url = link.attrib.get("href")
                break
        if not pdf_url and canonical_id:
            pdf_url = f"https://arxiv.org/pdf/{canonical_id}.pdf"

        raw_entry: dict[str, Any] = {
            "arxiv_id": canonical_id,
            "doi": doi,
            "title": title,
            "abstract": abstract,
            "published": published,
            "authors": authors,
            "journal_ref": journal_ref,
            "categories": categories,
            "pdf_url": pdf_url,
        }
        papers.append(normalize_arxiv_entry(raw_entry))

    return papers


class ArxivConnector:
    """Rate-limited client for the arXiv Atom API."""

    def __init__(
        self,
        *,
        client: httpx.Client | None = None,
        min_interval_seconds: float = 0.5,
        timeout: float = 20.0,
    ) -> None:
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=timeout,
            headers={"User-Agent": "RalyIngestionBot/0.1 (research@raly.local)"},
        )
        self.min_interval_seconds = min_interval_seconds
        self._last_request_ts = 0.0

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.min_interval_seconds:
            time.sleep(self.min_interval_seconds - elapsed)
        self._last_request_ts = time.monotonic()

    def search_papers(self, query: str, *, start: int = 0, max_results: int = 25) -> list[NormalizedPaper]:
        """Search arXiv papers by query string."""
        self._throttle()
        response = self.client.get(
            ARXIV_API_URL,
            params={
                "search_query": f"all:{query}",
                "start": start,
                "max_results": min(max_results, 200),
            },
        )
        response.raise_for_status()
        return parse_arxiv_feed(response.text)

    def lookup_arxiv_id(self, arxiv_id: str) -> NormalizedPaper | None:
        """Fetch metadata for a specific arXiv identifier."""
        clean_id = arxiv_id.strip().removeprefix("arXiv:").removeprefix("arxiv:")
        self._throttle()
        response = self.client.get(ARXIV_API_URL, params={"id_list": clean_id})
        response.raise_for_status()
        results = parse_arxiv_feed(response.text)
        return results[0] if results else None
