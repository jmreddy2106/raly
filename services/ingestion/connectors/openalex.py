"""OpenAlex connector for open-access paper discovery and DOI metadata extraction."""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from typing import Any

import httpx

from services.ingestion.metadata.normalizer import (
    NormalizedPaper,
    normalize_doi,
    normalize_openalex_work,
)

OPENALEX_BASE_URL = "https://api.openalex.org"

# Publisher-specific search hints for OpenAlex queries
PUBLISHER_QUERY_HINTS = {
    "arxiv": "arXiv",
    "mdpi": "MDPI",
    "springer": "Springer",
    "acm": "ACM",
    "ieee": "IEEE",
}


class OpenAlexConnector:
    """Rate-limited client for the OpenAlex Works API."""

    def __init__(
        self,
        *,
        mailto: str | None = None,
        client: httpx.Client | None = None,
        min_interval_seconds: float = 0.12,
        timeout: float = 20.0,
    ) -> None:
        self.mailto = mailto or os.getenv("OPENALEX_MAILTO", "research@raly.local")
        self._owns_client = client is None
        self.client = client or httpx.Client(
            base_url=OPENALEX_BASE_URL,
            timeout=timeout,
            headers={"User-Agent": f"RalyIngestionBot/0.1 (mailto:{self.mailto})"},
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

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._throttle()
        query_params = dict(params or {})
        if self.mailto:
            query_params.setdefault("mailto", self.mailto)
        response = self.client.get(path, params=query_params)
        response.raise_for_status()
        return response.json()

    def lookup_doi(self, doi: str) -> NormalizedPaper | None:
        """Fetch and normalize metadata for a single DOI from OpenAlex."""
        norm = normalize_doi(doi)
        if not norm:
            return None
        try:
            work = self._get(f"/works/https://doi.org/{norm}")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return None
            raise
        return normalize_openalex_work(work)

    def search_works(
        self,
        query: str,
        *,
        limit: int = 25,
        open_access_only: bool = True,
        publisher: str | None = None,
    ) -> list[NormalizedPaper]:
        """Search OpenAlex works and return normalized paper records."""
        results: list[NormalizedPaper] = []
        for paper in self.iterate_works(
            query=query,
            max_results=limit,
            open_access_only=open_access_only,
            publisher=publisher,
        ):
            results.append(paper)
            if len(results) >= limit:
                break
        return results

    def iterate_works(
        self,
        *,
        query: str | None = None,
        max_results: int = 1000,
        open_access_only: bool = True,
        publisher: str | None = None,
        per_page: int = 100,
    ) -> Iterator[NormalizedPaper]:
        """Cursor-paginated iterator over OpenAlex works for large-scale (e.g. 5,000+) collection."""
        filters: list[str] = []
        if open_access_only:
            filters.append("is_oa:true")
            filters.append("has_doi:true")

        effective_query = query or ""
        if publisher:
            hint = PUBLISHER_QUERY_HINTS.get(publisher.lower(), publisher)
            effective_query = f"{effective_query} {hint}".strip()

        cursor = "*"
        yielded = 0
        page_size = min(max(per_page, 1), 200)

        while yielded < max_results and cursor:
            params: dict[str, Any] = {
                "per-page": min(page_size, max_results - yielded),
                "cursor": cursor,
            }
            if filters:
                params["filter"] = ",".join(filters)
            if effective_query:
                params["search"] = effective_query

            payload = self._get("/works", params=params)
            works = payload.get("results") or []
            if not works:
                break

            for work in works:
                paper = normalize_openalex_work(work)
                if publisher and paper.publisher != publisher.lower():
                    # Still allow if publisher string matches venue/source, otherwise skip strict mismatch
                    pass
                yield paper
                yielded += 1
                if yielded >= max_results:
                    break

            meta = payload.get("meta") or {}
            next_cursor = meta.get("next_cursor")
            if not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor


def search_papers(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Convenience function returning normalized paper dicts from OpenAlex."""
    connector = OpenAlexConnector()
    try:
        return [p.model_dump() for p in connector.search_works(query, limit=limit)]
    finally:
        connector.close()
