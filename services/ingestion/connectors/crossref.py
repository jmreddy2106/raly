"""Crossref connector for DOI resolution and metadata extraction."""

from __future__ import annotations

import os
import time
from typing import Any

import httpx

from services.ingestion.metadata.normalizer import (
    NormalizedPaper,
    normalize_crossref_work,
    normalize_doi,
)

CROSSREF_BASE_URL = "https://api.crossref.org"


class CrossrefConnector:
    """Polite-pool client for the Crossref REST API."""

    def __init__(
        self,
        *,
        mailto: str | None = None,
        client: httpx.Client | None = None,
        min_interval_seconds: float = 0.15,
        timeout: float = 20.0,
    ) -> None:
        self.mailto = mailto or os.getenv("CROSSREF_MAILTO", "research@raly.local")
        self._owns_client = client is None
        self.client = client or httpx.Client(
            base_url=CROSSREF_BASE_URL,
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

    def lookup_doi(self, doi: str) -> NormalizedPaper | None:
        """Resolve a DOI via Crossref `/works/{doi}` and return NormalizedPaper."""
        norm = normalize_doi(doi)
        if not norm:
            return None
        self._throttle()
        try:
            response = self.client.get(f"/works/{norm}")
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return None
            raise
        payload = response.json()
        message = payload.get("message") or {}
        if not message:
            return None
        return normalize_crossref_work(message)

    def search_works(self, query: str, *, limit: int = 20) -> list[NormalizedPaper]:
        """Search Crossref works by query string."""
        self._throttle()
        response = self.client.get(
            "/works",
            params={"query": query, "rows": min(limit, 100)},
        )
        response.raise_for_status()
        items = (response.json().get("message") or {}).get("items") or []
        return [normalize_crossref_work(item) for item in items]


def lookup_doi(doi: str) -> dict[str, Any]:
    """Convenience function returning normalized metadata dict for a DOI."""
    connector = CrossrefConnector()
    try:
        paper = connector.lookup_doi(doi)
        if paper is None:
            raise LookupError(f"DOI not found in Crossref: {doi}")
        return paper.model_dump()
    finally:
        connector.close()
