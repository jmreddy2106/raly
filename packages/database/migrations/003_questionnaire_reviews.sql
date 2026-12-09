-- Versioned review questionnaire and per-question review responses

CREATE TABLE IF NOT EXISTS review_questions (
    question_id VARCHAR(64) PRIMARY KEY,
    review_dimension VARCHAR(64) NOT NULL,
    question_text TEXT NOT NULL,
    rubric_version VARCHAR(32) NOT NULL DEFAULT 'v1.0.0',
    signal_key VARCHAR(64) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_review_questions_dimension ON review_questions (review_dimension);

CREATE TABLE IF NOT EXISTS review_question_responses (
    id VARCHAR(64) PRIMARY KEY,
    review_id VARCHAR(255) NOT NULL REFERENCES paper_reviews (review_id) ON DELETE CASCADE,
    paper_id VARCHAR(255) NOT NULL,
    review_dimension VARCHAR(64) NOT NULL,
    question_id VARCHAR(64) NOT NULL,
    question_text TEXT NOT NULL,
    score INTEGER,
    evidence_quote TEXT NOT NULL,
    page_number INTEGER,
    section_name VARCHAR(128),
    supporting_source_dois JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendation TEXT NOT NULL,
    confidence DOUBLE PRECISION NOT NULL,
    assessment_status VARCHAR(64) NOT NULL,
    model_version VARCHAR(64) NOT NULL,
    review_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rqr_review_id ON review_question_responses (review_id);
CREATE INDEX IF NOT EXISTS idx_rqr_paper_id ON review_question_responses (paper_id);
CREATE INDEX IF NOT EXISTS idx_rqr_question_id ON review_question_responses (question_id);
