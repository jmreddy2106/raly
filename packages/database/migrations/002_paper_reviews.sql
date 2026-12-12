-- Raly Paper Reviews & SaaS Metering Schema

CREATE TABLE IF NOT EXISTS paper_reviews (
    id VARCHAR(64) PRIMARY KEY,
    review_id VARCHAR(255) NOT NULL UNIQUE,
    paper_id VARCHAR(255) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'queued',
    rubric_version VARCHAR(32) NOT NULL DEFAULT 'v1.0.0',
    overall_score DOUBLE PRECISION,
    grade VARCHAR(64),
    dimensions JSONB NOT NULL DEFAULT '{}'::jsonb,
    findings JSONB NOT NULL DEFAULT '[]'::jsonb,
    strengths JSONB NOT NULL DEFAULT '[]'::jsonb,
    weaknesses JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendations JSONB NOT NULL DEFAULT '[]'::jsonb,
    similarity_matches JSONB NOT NULL DEFAULT '[]'::jsonb,
    total_pages INTEGER NOT NULL DEFAULT 0,
    analyzed_pages INTEGER NOT NULL DEFAULT 0,
    free_pages_used INTEGER NOT NULL DEFAULT 0,
    billable_pages INTEGER NOT NULL DEFAULT 0,
    billing_tier VARCHAR(32) NOT NULL DEFAULT 'free',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_paper_reviews_paper_id ON paper_reviews (paper_id);
CREATE INDEX IF NOT EXISTS idx_paper_reviews_status ON paper_reviews (status);
