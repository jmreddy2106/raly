"""Paper metadata, DOI ingestion, and collector bot API routes."""

from __future__ import annotations

import os
import threading
from datetime import UTC, datetime
from itertools import combinations
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from packages.database.repositories.paper_repository import PaperRepository
from services.ingestion.bot.collector import OpenAccessCollectorBot
from services.search.pipeline import PaperVectorizationPipeline
from services.search.vector_store.pgvector_store import PgVectorStore
from sqlalchemy.orm import Session

from app.dependencies.database import get_db, get_session_factory
from app.schemas.paper import (
    CollectPapersRequest,
    CollectPapersResponse,
    IngestDOIRequest,
    IngestDOIResponse,
    IngestionJobResponse,
    PaperListResponse,
    PaperResponse,
)

router = APIRouter(prefix="/api/v1", tags=["papers"])


def get_collector_bot(session: Session) -> OpenAccessCollectorBot:
    pdf_dir = os.getenv("RALY_PDF_DIR", "data/pdfs")
    return OpenAccessCollectorBot(
        output_dir=pdf_dir,
        paper_repo=PaperRepository(session),
    )


_COLLECTOR_LOCK = threading.Lock()
_COLLECTOR_STOP_EVENT = threading.Event()
_COLLECTOR_STATE: dict[str, Any] = {
    "running": False,
    "stop_requested": False,
    "started_at": None,
    "finished_at": None,
    "query": "",
    "target_count": 0,
    "collected_count": 0,
    "new_papers": 0,
    "corpus_total": 0,
    "downloaded_count": 0,
    "failed_count": 0,
    "last_error": None,
}

_ADMIN_ROTATING_TOPICS = [
    "machine learning",
    "large language models",
    "computer vision",
    "biomedical clinical trials",
    "distributed systems",
    "cybersecurity cryptography",
    "bioinformatics genomics",
    "reinforcement learning",
    "software engineering",
    "quantum computing",
]


def _run_background_collector(query: str, target_count: int, publishers: list[str]) -> None:
    batch_size = min(10, max(1, target_count))
    topic_idx = 0
    try:
        with get_session_factory()() as init_session:
            start_total = PaperRepository(init_session).count_papers()
        with _COLLECTOR_LOCK:
            _COLLECTOR_STATE["corpus_total"] = start_total

        while not _COLLECTOR_STOP_EVENT.is_set():
            with _COLLECTOR_LOCK:
                remaining = max(0, target_count - int(_COLLECTOR_STATE["collected_count"]))
            if remaining <= 0:
                break
            step_target = min(batch_size, remaining)
            active_query = (
                query
                if topic_idx == 0 and query.strip()
                else _ADMIN_ROTATING_TOPICS[topic_idx % len(_ADMIN_ROTATING_TOPICS)]
            )
            topic_idx += 1

            with get_session_factory()() as session:
                repo = PaperRepository(session)
                pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(session))

                def _on_saved(paper: Any) -> None:
                    if paper.download_status == "downloaded" and paper.pdf_uri:
                        chunks = pipeline.index_pdf(
                            paper_id=paper.paper_id,
                            pdf_path=paper.pdf_uri,
                            metadata={"publisher": paper.publisher, "doi": paper.doi},
                        )
                        db_paper = repo.get_by_paper_id(paper.paper_id)
                        if db_paper is not None:
                            db_paper.vector_status = "indexed" if chunks > 0 else "failed"

                bot = OpenAccessCollectorBot(
                    output_dir=os.getenv("RALY_PDF_DIR", "data/pdfs"),
                    paper_repo=repo,
                    on_paper_saved=_on_saved,
                )
                try:
                    summary = bot.collect_open_access_corpus(
                        target_count=step_target,
                        publishers=publishers,
                        query=active_query,
                        download_pdfs=True,
                    )
                    session.commit()
                    current_total = repo.count_papers()
                finally:
                    bot.close()

            with _COLLECTOR_LOCK:
                _COLLECTOR_STATE["collected_count"] += summary.collected_count
                _COLLECTOR_STATE["downloaded_count"] += summary.downloaded_count
                _COLLECTOR_STATE["failed_count"] += summary.failed_count
                _COLLECTOR_STATE["corpus_total"] = current_total
                _COLLECTOR_STATE["new_papers"] = max(0, current_total - start_total)
                _COLLECTOR_STATE["query"] = active_query
            if topic_idx >= len(_ADMIN_ROTATING_TOPICS) and summary.collected_count == 0:
                break
    except Exception as exc:
        with _COLLECTOR_LOCK:
            _COLLECTOR_STATE["last_error"] = str(exc)
    finally:
        with _COLLECTOR_LOCK:
            _COLLECTOR_STATE["running"] = False
            _COLLECTOR_STATE["finished_at"] = datetime.now(UTC).isoformat()


@router.get("/papers/collect/status")
def get_admin_collector_status() -> dict[str, Any]:
    """Return current status of the admin-triggered background corpus collector."""
    with _COLLECTOR_LOCK:
        return dict(_COLLECTOR_STATE)


@router.post("/papers/collect/start")
def start_admin_collector(payload: CollectPapersRequest) -> dict[str, Any]:
    """Start background open-access corpus collection on behalf of an admin."""
    with _COLLECTOR_LOCK:
        if _COLLECTOR_STATE["running"]:
            return dict(_COLLECTOR_STATE)
        _COLLECTOR_STOP_EVENT.clear()
        _COLLECTOR_STATE.update(
            {
                "running": True,
                "stop_requested": False,
                "started_at": datetime.now(UTC).isoformat(),
                "finished_at": None,
                "query": payload.query,
                "target_count": payload.target_count,
                "collected_count": 0,
                "new_papers": 0,
                "downloaded_count": 0,
                "failed_count": 0,
                "last_error": None,
            }
        )
        thread = threading.Thread(
            target=_run_background_collector,
            args=(payload.query, payload.target_count, list(payload.publishers)),
            daemon=True,
        )
        thread.start()
        return dict(_COLLECTOR_STATE)


@router.post("/papers/collect/stop")
def stop_admin_collector() -> dict[str, Any]:
    """Request the background admin corpus collector to stop cleanly."""
    with _COLLECTOR_LOCK:
        if _COLLECTOR_STATE["running"]:
            _COLLECTOR_STOP_EVENT.set()
            _COLLECTOR_STATE["stop_requested"] = True
        return dict(_COLLECTOR_STATE)


@router.get("/papers", response_model=PaperListResponse)
def list_papers(
    db: Annotated[Session, Depends(get_db)],
    publisher: str | None = Query(default=None),
    download_status: str | None = Query(default=None),
    vector_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> PaperListResponse:
    repo = PaperRepository(db)
    items = repo.list_papers(
        publisher=publisher,
        download_status=download_status,
        vector_status=vector_status,
        limit=limit,
        offset=offset,
    )
    total = repo.count_papers(publisher=publisher)
    return PaperListResponse(
        total=total,
        items=[PaperResponse.model_validate(item) for item in items],
    )


@router.get("/papers/{paper_id:path}", response_model=PaperResponse)
def get_paper(paper_id: str, db: Annotated[Session, Depends(get_db)]) -> PaperResponse:
    repo = PaperRepository(db)
    paper = repo.get_by_paper_id(paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper not found: {paper_id}")
    return PaperResponse.model_validate(paper)


@router.post("/papers/ingest/doi", response_model=IngestDOIResponse)
def ingest_by_doi(
    payload: IngestDOIRequest,
    db: Annotated[Session, Depends(get_db)],
) -> IngestDOIResponse:
    bot = get_collector_bot(db)
    try:
        paper = bot.collect_by_doi(payload.doi, download_pdf=payload.download_pdf)
    finally:
        bot.close()

    if paper is None:
        raise HTTPException(status_code=404, detail=f"DOI could not be resolved: {payload.doi}")

    indexed_chunks = 0
    if payload.vectorize and paper.download_status == "downloaded" and paper.pdf_uri:
        pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(db))
        indexed_chunks = pipeline.index_pdf(
            paper_id=paper.paper_id,
            pdf_path=paper.pdf_uri,
            metadata={"publisher": paper.publisher, "doi": paper.doi},
        )
        repo = PaperRepository(db)
        db_paper = repo.get_by_paper_id(paper.paper_id)
        if db_paper is not None:
            db_paper.vector_status = "indexed" if indexed_chunks > 0 else "failed"
            paper.vector_status = db_paper.vector_status

    return IngestDOIResponse(
        paper=PaperResponse.model_validate(paper.model_dump()),
        indexed_chunks=indexed_chunks,
    )


@router.post("/papers/collect", response_model=CollectPapersResponse)
def collect_papers(
    payload: CollectPapersRequest,
    db: Annotated[Session, Depends(get_db)],
) -> CollectPapersResponse:
    repo = PaperRepository(db)
    pipeline = PaperVectorizationPipeline(vector_store=PgVectorStore(db)) if payload.vectorize else None

    def _on_saved(paper) -> None:
        if pipeline is not None and paper.download_status == "downloaded" and paper.pdf_uri:
            chunks = pipeline.index_pdf(
                paper_id=paper.paper_id,
                pdf_path=paper.pdf_uri,
                metadata={"publisher": paper.publisher, "doi": paper.doi},
            )
            db_paper = repo.get_by_paper_id(paper.paper_id)
            if db_paper is not None:
                db_paper.vector_status = "indexed" if chunks > 0 else "failed"

    bot = OpenAccessCollectorBot(
        output_dir=os.getenv("RALY_PDF_DIR", "data/pdfs"),
        paper_repo=repo,
        on_paper_saved=_on_saved if payload.vectorize else None,
    )
    try:
        summary = bot.collect_open_access_corpus(
            target_count=payload.target_count,
            publishers=payload.publishers,
            query=payload.query,
            download_pdfs=payload.download_pdfs,
        )
    finally:
        bot.close()

    return CollectPapersResponse(
        job_id=summary.job_id,
        target_count=summary.target_count,
        collected_count=summary.collected_count,
        downloaded_count=summary.downloaded_count,
        skipped_count=summary.skipped_count,
        failed_count=summary.failed_count,
        per_publisher=summary.per_publisher,
    )


def _paper_external_url(paper: Any) -> str:
    if getattr(paper, "pdf_url", None):
        return str(paper.pdf_url)
    if getattr(paper, "doi", None):
        return f"https://doi.org/{paper.doi}"
    if getattr(paper, "arxiv_id", None):
        return f"https://arxiv.org/abs/{paper.arxiv_id}"
    return f"/api/v1/papers/{paper.paper_id}"


@router.get("/authors/graph")
def get_author_collaboration_graph(
    db: Annotated[Session, Depends(get_db)],
    q: str = Query(default="", description="Author name substring to search"),
    depth: int = Query(default=1, ge=1, le=2),
    max_nodes: int = Query(default=45, ge=5, le=100),
) -> dict[str, Any]:
    """Build an interactive co-authorship graph for an author query from the database."""
    repo = PaperRepository(db)
    all_papers = repo.list_papers(limit=500, offset=0)

    author_paper_counts: dict[str, int] = {}
    for p in all_papers:
        for a in (p.authors or []):
            name = str(a).strip()
            if name:
                author_paper_counts[name] = author_paper_counts.get(name, 0) + 1

    available_authors = [
        {"name": name, "paper_count": count}
        for name, count in sorted(author_paper_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:20]
    ]

    cleaned_q = q.strip().lower()
    if cleaned_q:
        matched_authors = sorted(
            {name for name in author_paper_counts if cleaned_q in name.lower()}
        )
    else:
        matched_authors = [item["name"] for item in available_authors[:3]]

    matched_set = set(matched_authors)
    if not matched_set:
        return {
            "query": q,
            "depth": depth,
            "matched_authors": [],
            "available_authors": available_authors,
            "nodes": [],
            "edges": [],
            "stats": {"total_nodes": 0, "total_edges": 0, "matched_papers": 0},
        }

    # Hop 1: papers containing any matched author
    hop1_papers = [
        p for p in all_papers
        if any(str(a).strip() in matched_set for a in (p.authors or []))
    ]
    hop1_authors: set[str] = set()
    for p in hop1_papers:
        for a in (p.authors or []):
            name = str(a).strip()
            if name:
                hop1_authors.add(name)

    selected_papers = list(hop1_papers)
    if depth == 2:
        seen_ids = {p.paper_id for p in selected_papers}
        for p in all_papers:
            if p.paper_id in seen_ids:
                continue
            if any(str(a).strip() in hop1_authors for a in (p.authors or [])):
                selected_papers.append(p)
                seen_ids.add(p.paper_id)

    nodes_map: dict[str, dict[str, Any]] = {}
    edges_map: dict[tuple[str, str], dict[str, Any]] = {}

    for p in selected_papers:
        paper_authors = [str(a).strip() for a in (p.authors or []) if str(a).strip()]
        paper_summary = {
            "paper_id": p.paper_id,
            "title": p.title,
            "year": p.publication_year,
            "venue": p.venue,
            "publisher": p.publisher,
            "url": _paper_external_url(p),
        }

        for author_name in paper_authors:
            if author_name not in nodes_map and len(nodes_map) >= max_nodes:
                continue
            node = nodes_map.setdefault(
                author_name,
                {
                    "id": author_name,
                    "label": author_name,
                    "paper_count": author_paper_counts.get(author_name, 1),
                    "is_query_match": author_name in matched_set,
                    "hop": 0 if author_name in matched_set else (1 if author_name in hop1_authors else 2),
                    "affiliations": list(p.affiliations or [])[:3],
                    "years": [],
                    "papers": [],
                },
            )
            if p.publication_year and p.publication_year not in node["years"]:
                node["years"].append(p.publication_year)
            if all(existing["paper_id"] != p.paper_id for existing in node["papers"]):
                node["papers"].append(paper_summary)

        included_authors = [a for a in paper_authors if a in nodes_map]
        for a1, a2 in combinations(sorted(set(included_authors)), 2):
            key = (a1, a2)
            edge = edges_map.setdefault(
                key,
                {
                    "source": a1,
                    "target": a2,
                    "weight": 0,
                    "shared_papers": [],
                },
            )
            if all(sp["paper_id"] != p.paper_id for sp in edge["shared_papers"]):
                edge["weight"] += 1
                edge["shared_papers"].append(
                    {
                        "paper_id": p.paper_id,
                        "title": p.title,
                        "year": p.publication_year,
                        "url": paper_summary["url"],
                    }
                )

    for node in nodes_map.values():
        node["years"].sort()

    nodes = sorted(
        nodes_map.values(),
        key=lambda n: (n["hop"], -n["paper_count"], n["label"]),
    )
    edges = sorted(edges_map.values(), key=lambda e: (-e["weight"], e["source"], e["target"]))

    return {
        "query": q,
        "depth": depth,
        "matched_authors": matched_authors,
        "available_authors": available_authors,
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "matched_papers": len(selected_papers),
        },
    }


@router.get("/jobs/{job_id}", response_model=IngestionJobResponse)
def get_job(job_id: str, db: Annotated[Session, Depends(get_db)]) -> IngestionJobResponse:
    repo = PaperRepository(db)
    job = repo.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return IngestionJobResponse.model_validate(job)
