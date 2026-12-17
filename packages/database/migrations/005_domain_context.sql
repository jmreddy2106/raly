-- Persist domain-specific heuristic context on paper_reviews
ALTER TABLE paper_reviews
ADD COLUMN IF NOT EXISTS domain_context JSONB;
