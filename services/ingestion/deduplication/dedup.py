"""Deduplication utilities for ingested academic papers."""

from __future__ import annotations

import re

from services.ingestion.metadata.normalizer import NormalizedPaper, normalize_doi


def normalize_title_key(title: str) -> str:
    """Create a canonical alphanumeric title key for fuzzy duplicate detection."""
    return re.sub(r"[^a-z0-9]", "", title.lower())


class PaperDeduplicator:
    """Tracks seen identifiers (DOI, arXiv ID, PMC ID, title) across ingestion batches."""

    def __init__(self) -> None:
        self._seen_dois: set[str] = set()
        self._seen_arxiv: set[str] = set()
        self._seen_pmc: set[str] = set()
        self._seen_titles: set[str] = set()

    def is_duplicate(self, paper: NormalizedPaper) -> bool:
        doi = normalize_doi(paper.doi)
        if doi and doi in self._seen_dois:
            return True
        if paper.arxiv_id and paper.arxiv_id.lower() in self._seen_arxiv:
            return True
        if paper.pmc_id and paper.pmc_id.upper() in self._seen_pmc:
            return True
        title_key = normalize_title_key(paper.title)
        return bool(title_key and title_key in self._seen_titles)

    def mark_seen(self, paper: NormalizedPaper) -> None:
        doi = normalize_doi(paper.doi)
        if doi:
            self._seen_dois.add(doi)
        if paper.arxiv_id:
            self._seen_arxiv.add(paper.arxiv_id.lower())
        if paper.pmc_id:
            self._seen_pmc.add(paper.pmc_id.upper())
        title_key = normalize_title_key(paper.title)
        if title_key:
            self._seen_titles.add(title_key)

    def filter_unique(self, papers: list[NormalizedPaper]) -> list[NormalizedPaper]:
        unique: list[NormalizedPaper] = []
        for paper in papers:
            if not self.is_duplicate(paper):
                self.mark_seen(paper)
                unique.append(paper)
        return unique
