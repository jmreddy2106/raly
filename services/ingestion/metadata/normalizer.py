"""Metadata normalization, publisher classification, and OA license policy."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from pydantic import BaseModel, Field

SUPPORTED_PUBLISHERS = ("arxiv", "mdpi", "springer", "acm", "ieee")

PERMISSIVE_OA_STATUSES = {"gold", "green", "hybrid", "diamond"}

PERMISSIVE_LICENSE_PREFIXES = (
    "cc-by",
    "cc0",
    "public-domain",
    "pd",
    "arxiv",
    "open-access",
    "mit",
    "apache",
    "bsd",
    "ogl",
    "ieee-oapa",
)

RESTRICTIVE_LICENSE_MARKERS = (
    "all-rights-reserved",
    "closed",
    "no-tdm",
    "proprietary",
)

DOI_PREFIX_PUBLISHER_MAP = {
    "10.48550/": "arxiv",
    "10.3390/": "mdpi",
    "10.1007/": "springer",
    "10.1038/": "springer",
    "10.1186/": "springer",
    "10.1145/": "acm",
    "10.1109/": "ieee",
}


class NormalizedPaper(BaseModel):
    """Canonical paper metadata contract shared across ingestion, DB, and API."""

    paper_id: str
    title: str
    doi: str | None = None
    arxiv_id: str | None = None
    pmc_id: str | None = None
    openalex_id: str | None = None
    authors: list[str] = Field(default_factory=list)
    affiliations: list[str] = Field(default_factory=list)
    publication_year: int | None = None
    published_date: str | None = None
    venue: str | None = None
    publisher: str | None = None
    source: str | None = None
    is_open_access: bool = False
    oa_status: str | None = None
    license: str | None = None
    pdf_url: str | None = None
    pdf_uri: str | None = None
    pdf_sha256: str | None = None
    pdf_size_bytes: int | None = None
    download_status: str = "pending"
    vector_status: str = "pending"
    abstract: str | None = None
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


def normalize_doi(doi: str | None) -> str | None:
    """Normalize a DOI to lowercase bare form (e.g. '10.3390/s23010001')."""
    if not doi:
        return None
    cleaned = doi.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if cleaned.lower().startswith(prefix):
            cleaned = cleaned[len(prefix) :]
    cleaned = cleaned.strip().lower()
    return cleaned or None


def make_paper_id(
    *,
    doi: str | None = None,
    arxiv_id: str | None = None,
    pmc_id: str | None = None,
    openalex_id: str | None = None,
    title: str = "",
) -> str:
    """Create a deterministic, filesystem-safe paper_id."""
    if doi:
        return f"doi:{doi}"
    if arxiv_id:
        return f"arxiv:{arxiv_id}"
    if pmc_id:
        return f"pmc:{pmc_id}"
    if openalex_id:
        return f"openalex:{openalex_id.rstrip('/').split('/')[-1]}"
    digest = hashlib.sha256(title.strip().lower().encode("utf-8")).hexdigest()[:16]
    return f"title:{digest}"


def infer_publisher(
    *,
    doi: str | None = None,
    publisher_name: str | None = None,
    venue: str | None = None,
    pdf_url: str | None = None,
) -> str:
    """Classify paper into canonical publisher buckets (arxiv, mdpi, springer, acm, ieee, or other)."""
    norm_doi = normalize_doi(doi)
    if norm_doi:
        for prefix, pub in DOI_PREFIX_PUBLISHER_MAP.items():
            if norm_doi.startswith(prefix):
                return pub

    combined = " ".join(filter(None, [publisher_name, venue, pdf_url])).lower()
    if "arxiv" in combined:
        return "arxiv"
    if "mdpi" in combined:
        return "mdpi"
    if any(tok in combined for tok in ("springer", "nature", "biomed central", "bmc")):
        return "springer"
    if "acm" in combined or "association for computing machinery" in combined:
        return "acm"
    if "ieee" in combined:
        return "ieee"
    return (publisher_name or "other").strip().lower()[:128] or "other"


def is_pdf_download_permitted(paper: NormalizedPaper) -> tuple[bool, str]:
    """
    Evaluate whether full-text PDF download is permitted by source OA status and license.

    Returns (permitted, reason_status) where reason_status is 'permitted',
    'skipped_not_oa', or 'skipped_license'.
    """
    if not paper.pdf_url:
        return False, "skipped_not_oa"

    oa_status = (paper.oa_status or "").strip().lower()
    lic = (paper.license or "").strip().lower()

    if any(marker in lic for marker in RESTRICTIVE_LICENSE_MARKERS):
        return False, "skipped_license"

    oa_allowed = (
        paper.is_open_access
        or oa_status in PERMISSIVE_OA_STATUSES
        or paper.publisher == "arxiv"
        or paper.source in {"arxiv", "pmc"}
    )
    if not oa_allowed:
        return False, "skipped_not_oa"

    if lic:
        if any(lic.startswith(prefix) or prefix in lic for prefix in PERMISSIVE_LICENSE_PREFIXES):
            return True, "permitted"
        # Some OA APIs return URLs like https://creativecommons.org/licenses/by/4.0/
        if "creativecommons.org/licenses/" in lic:
            return True, "permitted"
        return False, "skipped_license"

    # If OA status is explicitly gold/green/hybrid/diamond (or arXiv/PMC) and no restrictive license
    return True, "permitted"


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str | None:
    """Reconstruct plain-text abstract from OpenAlex abstract_inverted_index."""
    if not inverted_index:
        return None
    positions: dict[int, str] = {}
    for word, idxs in inverted_index.items():
        for idx in idxs:
            positions[idx] = word
    if not positions:
        return None
    max_idx = max(positions.keys())
    words = [positions.get(i, "") for i in range(max_idx + 1)]
    text = " ".join(w for w in words if w)
    return re.sub(r"\s+", " ", text).strip() or None


def normalize_openalex_work(work: dict[str, Any]) -> NormalizedPaper:
    """Normalize an OpenAlex Work JSON object into NormalizedPaper."""
    doi = normalize_doi(work.get("doi"))
    ids = work.get("ids") or {}
    openalex_id = work.get("id") or ids.get("openalex")
    pmid = ids.get("pmid")
    pmc_id = ids.get("pmcid")
    if isinstance(pmc_id, str) and "/" in pmc_id:
        pmc_id = pmc_id.rstrip("/").split("/")[-1]

    arxiv_id: str | None = None
    if doi and doi.startswith("10.48550/arxiv."):
        arxiv_id = doi.split("10.48550/arxiv.", 1)[1]

    authors: list[str] = []
    affiliations_set: set[str] = set()
    for authorship in work.get("authorships") or []:
        author_obj = authorship.get("author") or {}
        name = author_obj.get("display_name")
        if name:
            authors.append(name)
        for inst in authorship.get("institutions") or []:
            inst_name = inst.get("display_name")
            if inst_name:
                affiliations_set.add(inst_name)

    primary_loc = work.get("primary_location") or {}
    best_oa = work.get("best_oa_location") or {}
    source_obj = primary_loc.get("source") or best_oa.get("source") or {}
    venue = source_obj.get("display_name")
    publisher_name = source_obj.get("host_organization_name")

    oa_info = work.get("open_access") or {}
    is_oa = bool(oa_info.get("is_oa", False))
    oa_status = oa_info.get("oa_status")

    pdf_url = best_oa.get("pdf_url") or primary_loc.get("pdf_url")
    if not pdf_url:
        for loc in work.get("oa_locations") or []:
            candidate = loc.get("pdf_url")
            if candidate and not candidate.lower().endswith((".html", ".htm")):
                pdf_url = candidate
                break
    if not pdf_url or pdf_url.lower().endswith((".html", ".htm")):
        if arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        else:
            pdf_url = pdf_url or oa_info.get("oa_url")

    license_val = best_oa.get("license") or primary_loc.get("license")
    publisher = infer_publisher(
        doi=doi,
        publisher_name=publisher_name,
        venue=venue,
        pdf_url=pdf_url,
    )

    title = (work.get("title") or work.get("display_name") or "Untitled").strip()
    paper_id = make_paper_id(
        doi=doi,
        arxiv_id=arxiv_id,
        pmc_id=pmc_id,
        openalex_id=openalex_id,
        title=title,
    )
    abstract = reconstruct_openalex_abstract(work.get("abstract_inverted_index"))

    return NormalizedPaper(
        paper_id=paper_id,
        title=title,
        doi=doi,
        arxiv_id=arxiv_id,
        pmc_id=pmc_id,
        openalex_id=openalex_id,
        authors=authors,
        affiliations=sorted(affiliations_set),
        publication_year=work.get("publication_year"),
        published_date=work.get("publication_date"),
        venue=venue,
        publisher=publisher,
        source="openalex",
        is_open_access=is_oa,
        oa_status=oa_status,
        license=license_val,
        pdf_url=pdf_url,
        abstract=abstract,
        raw_metadata={"openalex_id": openalex_id, "pmid": pmid, "cited_by_count": work.get("cited_by_count")},
    )


def normalize_crossref_work(work: dict[str, Any]) -> NormalizedPaper:
    """Normalize a Crossref Work JSON object into NormalizedPaper."""
    doi = normalize_doi(work.get("DOI"))
    titles = work.get("title") or []
    title = (titles[0] if titles else "Untitled").strip()

    authors: list[str] = []
    affiliations_set: set[str] = set()
    for author in work.get("author") or []:
        given = author.get("given", "").strip()
        family = author.get("family", "").strip()
        full_name = " ".join(part for part in (given, family) if part) or author.get("name", "")
        if full_name:
            authors.append(full_name)
        for aff in author.get("affiliation") or []:
            aff_name = aff.get("name")
            if aff_name:
                affiliations_set.add(aff_name)

    container = work.get("container-title") or []
    venue = container[0] if container else None
    publisher_name = work.get("publisher")

    pub_year: int | None = None
    published_date: str | None = None
    date_parts = ((work.get("published") or work.get("published-print") or work.get("issued") or {}).get("date-parts") or [[]])[0]
    if date_parts:
        pub_year = int(date_parts[0])
        published_date = "-".join(str(p).zfill(2) for p in date_parts)

    # Extract permissive license if present
    license_val: str | None = None
    for lic in work.get("license") or []:
        url = lic.get("URL")
        if url:
            license_val = url
            break

    # Extract TDM / full-text PDF link if available
    pdf_url: str | None = None
    for link in work.get("link") or []:
        if link.get("content-type") == "application/pdf" and link.get("URL"):
            pdf_url = link["URL"]
            break

    arxiv_id: str | None = None
    if doi and doi.startswith("10.48550/arxiv."):
        arxiv_id = doi.split("10.48550/arxiv.", 1)[1]
        if not pdf_url:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

    is_oa = bool(
        arxiv_id
        or (license_val and ("creativecommons.org" in license_val.lower() or "cc-by" in license_val.lower()))
    )
    oa_status = "green" if arxiv_id else ("gold" if is_oa else None)

    abstract_raw = work.get("abstract")
    abstract = re.sub(r"<[^>]+>", " ", abstract_raw).strip() if abstract_raw else None
    if abstract:
        abstract = re.sub(r"\s+", " ", abstract)

    publisher = infer_publisher(
        doi=doi,
        publisher_name=publisher_name,
        venue=venue,
        pdf_url=pdf_url,
    )
    paper_id = make_paper_id(doi=doi, arxiv_id=arxiv_id, title=title)

    return NormalizedPaper(
        paper_id=paper_id,
        title=title,
        doi=doi,
        arxiv_id=arxiv_id,
        authors=authors,
        affiliations=sorted(affiliations_set),
        publication_year=pub_year,
        published_date=published_date,
        venue=venue,
        publisher=publisher,
        source="crossref",
        is_open_access=is_oa,
        oa_status=oa_status,
        license=license_val,
        pdf_url=pdf_url,
        abstract=abstract,
        raw_metadata={"crossref_type": work.get("type"), "is_referenced_by_count": work.get("is-referenced-by-count")},
    )


def normalize_arxiv_entry(entry: dict[str, Any]) -> NormalizedPaper:
    """Normalize a parsed arXiv Atom entry dict into NormalizedPaper."""
    arxiv_id = str(entry.get("arxiv_id", "")).strip()
    doi = normalize_doi(entry.get("doi")) or (f"10.48550/arxiv.{arxiv_id}" if arxiv_id else None)
    title = re.sub(r"\s+", " ", str(entry.get("title") or "Untitled")).strip()
    abstract = re.sub(r"\s+", " ", str(entry.get("abstract") or "")).strip() or None
    published = entry.get("published")
    pub_year = int(published[:4]) if published and len(published) >= 4 and published[:4].isdigit() else None
    pdf_url = entry.get("pdf_url") or (f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else None)

    return NormalizedPaper(
        paper_id=make_paper_id(doi=doi, arxiv_id=arxiv_id, title=title),
        title=title,
        doi=doi,
        arxiv_id=arxiv_id or None,
        authors=entry.get("authors") or [],
        affiliations=[],
        publication_year=pub_year,
        published_date=published[:10] if published else None,
        venue=entry.get("journal_ref") or "arXiv",
        publisher="arxiv",
        source="arxiv",
        is_open_access=True,
        oa_status="green",
        license=entry.get("license") or "arxiv-nonexclusive",
        pdf_url=pdf_url,
        abstract=abstract,
        raw_metadata={"categories": entry.get("categories") or []},
    )


def normalize_pmc_record(record: dict[str, Any]) -> NormalizedPaper:
    """Normalize a PubMed Central OA summary record into NormalizedPaper."""
    pmc_id = str(record.get("pmc_id") or "").strip()
    if pmc_id and not pmc_id.upper().startswith("PMC"):
        pmc_id = f"PMC{pmc_id}"
    doi = normalize_doi(record.get("doi"))
    title = (record.get("title") or "Untitled").strip()
    pdf_url = record.get("pdf_url") or (
        f"https://pmc.ncbi.nlm.nih.gov/articles/{pmc_id}/pdf/" if pmc_id else None
    )
    publisher = infer_publisher(
        doi=doi,
        publisher_name=record.get("publisher"),
        venue=record.get("venue"),
        pdf_url=pdf_url,
    )
    return NormalizedPaper(
        paper_id=make_paper_id(doi=doi, pmc_id=pmc_id, title=title),
        title=title,
        doi=doi,
        pmc_id=pmc_id or None,
        authors=record.get("authors") or [],
        affiliations=[],
        publication_year=record.get("publication_year"),
        published_date=record.get("published_date"),
        venue=record.get("venue"),
        publisher=publisher,
        source="pmc",
        is_open_access=True,
        oa_status="gold",
        license=record.get("license") or "open-access",
        pdf_url=pdf_url,
        abstract=record.get("abstract"),
        raw_metadata={"pmid": record.get("pmid")},
    )
