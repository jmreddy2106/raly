-- Persist manuscript document type classification context on paper_reviews

ALTER TABLE paper_reviews
    ADD COLUMN IF NOT EXISTS document_type_context JSONB;
