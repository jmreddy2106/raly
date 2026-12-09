from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure repository root (containing packages/ and services/) is importable
_REPO_ROOT = str(
    next(
        (p for p in Path(__file__).resolve().parents if (p / "packages").is_dir()),
        Path(__file__).resolve().parent.parent,
    )
)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.api.routes.papers import router as papers_router
from app.api.routes.reviews import router as reviews_router
from app.api.routes.search import router as search_router

app = FastAPI(
    title="Raly API",
    description="Research discovery, permitted OA ingestion, and pgvector search API",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(papers_router)
app.include_router(reviews_router)
app.include_router(search_router)


@app.get("/")
def root():
    return {
        "service": "Raly API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "api": "/api/v1",
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "raly-api"}


@app.get("/api/v1")
def api_root():
    return {"service": "Raly", "version": "v1"}
