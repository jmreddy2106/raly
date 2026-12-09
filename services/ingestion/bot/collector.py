"""Open-access DOI & multi-publisher collection bot (up to 5,000+ papers)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from packages.database.models.paper import IngestionJob
from packages.database.repositories.paper_repository import PaperRepository
from services.ingestion.connectors.arxiv import ArxivConnector
from services.ingestion.connectors.crossref import CrossrefConnector
from services.ingestion.connectors.openalex import OpenAlexConnector
from services.ingestion.connectors.pmc import PMCConnector
from services.ingestion.deduplication.dedup import PaperDeduplicator
from services.ingestion.downloader.pdf_downloader import PermittedPDFDownloader
from services.ingestion.metadata.normalizer import (
    SUPPORTED_PUBLISHERS,
    NormalizedPaper,
    normalize_doi,
)


@dataclass
class CollectionSummary:
    """Summary metrics from an ingestion bot run."""

    job_id: str
    target_count: int
    collected_count: int = 0
    downloaded_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    per_publisher: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


class OpenAccessCollectorBot:
    """
    Bot to discover open-access papers by DOI or publisher query,
    extract normalized metadata, download permitted PDFs locally, and persist records.
    """

    def __init__(
        self,
        *,
        output_dir: str | Path = "data/pdfs",
        openalex: OpenAlexConnector | None = None,
        crossref: CrossrefConnector | None = None,
        arxiv: ArxivConnector | None = None,
        pmc: PMCConnector | None = None,
        downloader: PermittedPDFDownloader | None = None,
        paper_repo: PaperRepository | None = None,
        on_paper_saved: Callable[[NormalizedPaper], None] | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_index_path = self.output_dir / "metadata.jsonl"

        self.openalex = openalex or OpenAlexConnector()
        self.crossref = crossref or CrossrefConnector()
        self.arxiv = arxiv or ArxivConnector()
        self.pmc = pmc or PMCConnector()
        self.downloader = downloader or PermittedPDFDownloader(output_dir=self.output_dir)
        self.paper_repo = paper_repo
        self.on_paper_saved = on_paper_saved
        self.deduplicator = PaperDeduplicator()

    def close(self) -> None:
        self.openalex.close()
        self.crossref.close()
        self.arxiv.close()
        self.pmc.close()
        self.downloader.close()

    def resolve_doi(self, doi: str) -> NormalizedPaper | None:
        """
        Extract and merge metadata for a DOI from approved sources:
        OpenAlex -> Crossref fallback -> arXiv (for 10.48550/arxiv.*).
        """
        norm = normalize_doi(doi)
        if not norm:
            return None

        paper = self.openalex.lookup_doi(norm)
        if paper is None:
            paper = self.crossref.lookup_doi(norm)
        elif not paper.pdf_url:
            # Enrich missing PDF link from Crossref if available
            cr_paper = self.crossref.lookup_doi(norm)
            if cr_paper and cr_paper.pdf_url:
                paper.pdf_url = cr_paper.pdf_url
                paper.license = paper.license or cr_paper.license

        if paper is None and norm.startswith("10.48550/arxiv."):
            arxiv_id = norm.split("10.48550/arxiv.", 1)[1]
            paper = self.arxiv.lookup_arxiv_id(arxiv_id)

        return paper

    def _persist_paper(self, paper: NormalizedPaper) -> None:
        # Append to local JSONL metadata store
        with self.metadata_index_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(paper.model_dump(), ensure_ascii=False) + "\n")

        if self.paper_repo is not None:
            self.paper_repo.upsert_paper(paper.model_dump())

        if self.on_paper_saved is not None:
            self.on_paper_saved(paper)

    def collect_by_doi(self, doi: str, *, download_pdf: bool = True) -> NormalizedPaper | None:
        """Resolve a single DOI, download permitted PDF, and persist metadata."""
        paper = self.resolve_doi(doi)
        if paper is None:
            return None
        if download_pdf:
            self.downloader.download(paper)
        self._persist_paper(paper)
        return paper

    def collect_from_doi_list(
        self,
        dois: Iterable[str],
        *,
        download_pdfs: bool = True,
    ) -> CollectionSummary:
        """Collect metadata and permitted PDFs for an explicit list of DOIs."""
        summary = CollectionSummary(job_id=str(uuid.uuid4()), target_count=0)
        for raw_doi in dois:
            doi = normalize_doi(raw_doi)
            if not doi:
                continue
            summary.target_count += 1
            try:
                paper = self.resolve_doi(doi)
                if paper is None:
                    summary.failed_count += 1
                    continue
                if self.deduplicator.is_duplicate(paper):
                    continue
                self.deduplicator.mark_seen(paper)

                if download_pdfs:
                    self.downloader.download(paper)
                self._persist_paper(paper)

                summary.collected_count += 1
                pub = paper.publisher or "other"
                summary.per_publisher[pub] = summary.per_publisher.get(pub, 0) + 1

                if paper.download_status == "downloaded":
                    summary.downloaded_count += 1
                elif paper.download_status.startswith("skipped"):
                    summary.skipped_count += 1
                elif paper.download_status == "failed":
                    summary.failed_count += 1
            except (httpx.HTTPError, ValueError, RuntimeError, OSError) as exc:
                summary.failed_count += 1
                summary.errors.append(f"{doi}: {exc}")
        return summary

    def collect_open_access_corpus(
        self,
        *,
        target_count: int = 5000,
        publishers: tuple[str, ...] | list[str] = SUPPORTED_PUBLISHERS,
        query: str = "machine learning",
        download_pdfs: bool = True,
    ) -> CollectionSummary:
        """
        Collect up to `target_count` open-access papers balanced across the target publishers
        (arxiv, mdpi, springer, acm, ieee) using approved OA APIs.
        """
        job_id = str(uuid.uuid4())
        pub_list = [p.strip().lower() for p in publishers if p.strip()] or list(SUPPORTED_PUBLISHERS)
        per_pub_quota = max(1, (target_count + len(pub_list) - 1) // len(pub_list))

        summary = CollectionSummary(job_id=job_id, target_count=target_count)
        if self.paper_repo is not None:
            self.paper_repo.create_job(
                IngestionJob(
                    id=job_id,
                    job_name=f"oa-collect-{query[:40]}",
                    source="openalex+arxiv",
                    query=query,
                    publisher_filter=pub_list,
                    target_count=target_count,
                    status="running",
                )
            )

        for pub in pub_list:
            if summary.collected_count >= target_count:
                break
            remaining_global = target_count - summary.collected_count
            pub_target = min(per_pub_quota, remaining_global)
            pub_collected = 0

            try:
                if pub == "arxiv":
                    stream = self._iter_arxiv_and_openalex(query=query, limit=pub_target * 2)
                else:
                    stream = self.openalex.iterate_works(
                        query=query,
                        max_results=pub_target * 2,
                        open_access_only=True,
                        publisher=pub,
                    )

                for paper in stream:
                    if pub_collected >= pub_target or summary.collected_count >= target_count:
                        break
                    if self.deduplicator.is_duplicate(paper):
                        continue
                    self.deduplicator.mark_seen(paper)

                    if download_pdfs:
                        self.downloader.download(paper)
                    self._persist_paper(paper)

                    pub_collected += 1
                    summary.collected_count += 1
                    actual_pub = paper.publisher or pub
                    summary.per_publisher[actual_pub] = summary.per_publisher.get(actual_pub, 0) + 1

                    if paper.download_status == "downloaded":
                        summary.downloaded_count += 1
                    elif paper.download_status.startswith("skipped"):
                        summary.skipped_count += 1
                    elif paper.download_status == "failed":
                        summary.failed_count += 1
            except (httpx.HTTPError, ValueError, RuntimeError, OSError) as exc:
                summary.failed_count += 1
                summary.errors.append(f"publisher={pub}: {exc}")

        if self.paper_repo is not None:
            job = self.paper_repo.get_job(job_id)
            if job is not None:
                job.collected_count = summary.collected_count
                job.downloaded_count = summary.downloaded_count
                job.failed_count = summary.failed_count
                job.error_log = summary.errors
                job.status = "completed"

        return summary

    def _iter_arxiv_and_openalex(self, *, query: str, limit: int) -> Iterable[NormalizedPaper]:
        """Yield from arXiv Atom API first, then OpenAlex arXiv works if more are needed."""
        fetched = 0
        start = 0
        batch = min(100, limit)
        while fetched < limit:
            entries = self.arxiv.search_papers(query, start=start, max_results=batch)
            if not entries:
                break
            for entry in entries:
                yield entry
                fetched += 1
                if fetched >= limit:
                    return
            start += len(entries)
            if len(entries) < batch:
                break

        if fetched < limit:
            yield from self.openalex.iterate_works(
                query=query,
                max_results=limit - fetched,
                open_access_only=True,
                publisher="arxiv",
            )
