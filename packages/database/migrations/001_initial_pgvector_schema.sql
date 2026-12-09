-- Raly initial PostgreSQL + pgvector schema
-- Creates papers, paper_chunks (with vector embeddings), and ingestion_jobs tables.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS papers (
    id VARCHAR(64) PRIMARY KEY,
    paper_id VARCHAR(255) NOT NULL UNIQUE,
    doi VARCHAR(255) UNIQUE,
    arxiv_id VARCHAR(64),
    pmc_id VARCHAR(64),
    openalex_id VARCHAR(128),
    title TEXT NOT NULL,
    abstract TEXT,
    authors JSONB NOT NULL DEFAULT '[]'::jsonb,
    affiliations JSONB NOT NULL DEFAULT '[]'::jsonb,
    publication_year INTEGER,
    published_date VARCHAR(32),
    venue VARCHAR(512),
    publisher VARCHAR(128),
    source VARCHAR(64),
    is_open_access BOOLEAN NOT NULL DEFAULT FALSE,
    oa_status VARCHAR(32),
    license VARCHAR(128),
    pdf_url TEXT,
    pdf_uri TEXT,
    pdf_sha256 VARCHAR(64),
    pdf_size_bytes INTEGER,
    download_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    vector_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    raw_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_papers_doi ON papers (doi);
CREATE INDEX IF NOT EXISTS idx_papers_arxiv_id ON papers (arxiv_id);
CREATE INDEX IF NOT EXISTS idx_papers_pmc_id ON papers (pmc_id);
CREATE INDEX IF NOT EXISTS idx_papers_publisher ON papers (publisher);
CREATE INDEX IF NOT EXISTS idx_papers_download_status ON papers (download_status);
CREATE INDEX IF NOT EXISTS idx_papers_vector_status ON papers (vector_status);

CREATE TABLE IF NOT EXISTS paper_chunks (
    id VARCHAR(64) PRIMARY KEY,
    paper_id VARCHAR(255) NOT NULL REFERENCES papers (paper_id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    section_name VARCHAR(128),
    page_number INTEGER,
    content TEXT NOT NULL,
    token_count INTEGER NOT NULL DEFAULT 0,
    embedding vector(384) NOT NULL,
    metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_paper_chunk_index UNIQUE (paper_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_paper_chunks_paper_id ON paper_chunks (paper_id);
CREATE INDEX IF NOT EXISTS idx_paper_chunks_embedding_hnsw
    ON paper_chunks USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id VARCHAR(64) PRIMARY KEY,
    job_name VARCHAR(255) NOT NULL,
    source VARCHAR(64) NOT NULL,
    query TEXT,
    publisher_filter JSONB NOT NULL DEFAULT '[]'::jsonb,
    target_count INTEGER NOT NULL DEFAULT 0,
    collected_count INTEGER NOT NULL DEFAULT 0,
    downloaded_count INTEGER NOT NULL DEFAULT 0,
    indexed_count INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    error_log JSONB NOT NULL DEFAULT '[]'::jsonb,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);
