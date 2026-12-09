"""PubMed Central (PMC) connector using NCBI E-utilities."""

from __future__ import annotations

import time
from typing import Any

import httpx

from services.ingestion.metadata.normalizer import NormalizedPaper, normalize_pmc_record

NCBI_EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


class PMCConnector:
    """Rate-limited client for PubMed Central Open Access papers."""

    def __init__(
        self,
        *,
        client: httpx.Client | None = None,
        min_interval_seconds: float = 0.35,
        timeout: float = 20.0,
    ) -> None:
        self._owns_client = client is None
        self.client = client or httpx.Client(
            base_url=NCBI_EUTILS_BASE,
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

    def search_papers(self, query: str, *, limit: int = 20) -> list[NormalizedPaper]:
        """Search PMC open-access subset and fetch summaries."""
        self._throttle()
        search_resp = self.client.get(
            "/esearch.fcgi",
            params={
                "db": "pmc",
                "term": f"{query} AND open access[filter]",
                "retmax": min(limit, 100),
                "retmode": "json",
            },
        )
        search_resp.raise_for_status()
        id_list = (search_resp.json().get("esearchresult") or {}).get("idlist") or []
        if not id_list:
            return []

        self._throttle()
        summary_resp = self.client.get(
            "/esummary.fcgi",
            params={"db": "pmc", "id": ",".join(id_list), "retmode": "json"},
        )
        summary_resp.raise_for_status()
        result_map = summary_resp.json().get("result") or {}

        papers: list[NormalizedPaper] = []
        for uid in id_list:
            item: dict[str, Any] | None = result_map.get(uid)
            if not item or not isinstance(item, dict):
                continue
            doi: str | None = None
            pmid: str | None = None
            pmc_id: str | None = f"PMC{uid}"
            for art_id in item.get("articleids") or []:
                idtype = art_id.get("idtype")
                if idtype == "doi":
                    doi = art_id.get("value")
                elif idtype == "pmcid":
                    pmc_id = art_id.get("value")
                elif idtype == "pmid":
                    pmid = art_id.get("value")

            authors = [a.get("name", "") for a in item.get("authors") or [] if a.get("name")]
            pub_date = item.get("pubdate", "")
            pub_year = int(pub_date[:4]) if pub_date and pub_date[:4].isdigit() else None

            papers.append(
                normalize_pmc_record(
                    {
                        "pmc_id": pmc_id,
                        "pmid": pmid,
                        "doi": doi,
                        "title": item.get("title") or "Untitled",
                        "authors": authors,
                        "publication_year": pub_year,
                        "published_date": pub_date,
                        "venue": item.get("fulljournalname") or item.get("source"),
                        "publisher": item.get("source"),
                    }
                )
            )
        return papers
