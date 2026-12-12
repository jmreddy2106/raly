"""Permitted open-access PDF downloader with license checks and local storage."""

from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from services.ingestion.metadata.normalizer import (
    NormalizedPaper,
    is_pdf_download_permitted,
)


def sanitize_filename(identifier: str) -> str:
    """Convert a DOI or paper_id into a safe filename stem."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", identifier.strip())
    return cleaned.strip("_")[:180] or "paper"


class PermittedPDFDownloader:
    """Downloads full-text PDFs only when OA status and license permit."""

    def __init__(
        self,
        output_dir: str | Path = "data/pdfs",
        *,
        client: httpx.Client | None = None,
        min_domain_interval: float = 0.5,
        timeout: float = 30.0,
        user_agent: str = "RalyIngestionBot/0.1 (mailto:research@raly.local)",
    ) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": user_agent, "Accept": "application/pdf,*/*;q=0.8"},
        )
        self.min_domain_interval = min_domain_interval
        self._domain_last_ts: dict[str, float] = {}

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _throttle_domain(self, url: str) -> None:
        host = urlparse(url).netloc.lower()
        last_ts = self._domain_last_ts.get(host, 0.0)
        elapsed = time.monotonic() - last_ts
        if elapsed < self.min_domain_interval:
            time.sleep(self.min_domain_interval - elapsed)
        self._domain_last_ts[host] = time.monotonic()

    def target_path_for(self, paper: NormalizedPaper) -> Path:
        publisher = sanitize_filename(paper.publisher or "other").lower()
        year = str(paper.publication_year or "unknown")
        stem = sanitize_filename(paper.doi or paper.arxiv_id or paper.paper_id)
        return self.output_dir / publisher / year / f"{stem}.pdf"

    def download(self, paper: NormalizedPaper, *, overwrite: bool = False) -> NormalizedPaper:
        """
        Verify OA/license permission and download PDF to local storage.

        Updates `paper.download_status`, `paper.pdf_uri`, `paper.pdf_sha256`,
        and `paper.pdf_size_bytes` in place and returns the updated model.
        """
        permitted, reason = is_pdf_download_permitted(paper)
        if not permitted or not paper.pdf_url:
            paper.download_status = reason
            return paper

        dest = self.target_path_for(paper)
        dest.parent.mkdir(parents=True, exist_ok=True)

        if dest.exists() and not overwrite and dest.stat().st_size > 0:
            raw = dest.read_bytes()
            if raw.startswith(b"%PDF-"):
                paper.pdf_uri = str(dest)
                paper.pdf_sha256 = hashlib.sha256(raw).hexdigest()
                paper.pdf_size_bytes = len(raw)
                paper.download_status = "downloaded"
                return paper

        candidate_urls = [paper.pdf_url]
        if paper.arxiv_id:
            arxiv_pdf = f"https://arxiv.org/pdf/{paper.arxiv_id}.pdf"
            if arxiv_pdf not in candidate_urls:
                candidate_urls.append(arxiv_pdf)

        for url in candidate_urls:
            self._throttle_domain(url)
            try:
                response = self.client.get(url)
                response.raise_for_status()
            except httpx.HTTPError:
                continue

            content = response.content
            if content.startswith(b"%PDF-"):
                dest.write_bytes(content)
                paper.pdf_url = url
                paper.pdf_uri = str(dest)
                paper.pdf_sha256 = hashlib.sha256(content).hexdigest()
                paper.pdf_size_bytes = len(content)
                paper.download_status = "downloaded"
                return paper

        paper.download_status = "failed"
        return paper
