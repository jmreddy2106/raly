-- Add editor decision support for journal and conference review workflows

ALTER TABLE paper_reviews
    ALTER COLUMN grade TYPE VARCHAR(64),
    ADD COLUMN IF NOT EXISTS suggested_decision VARCHAR(32),
    ADD COLUMN IF NOT EXISTS editor_decision VARCHAR(32),
    ADD COLUMN IF NOT EXISTS editor_notes TEXT,
    ADD COLUMN IF NOT EXISTS decided_at TIMESTAMPTZ;
