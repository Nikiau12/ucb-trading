-- A second verdict for the exact context saved by the existing shadow review.
CREATE TABLE advisor_signal_media_reviews (
    signal_id BIGINT NOT NULL,
    attempt SMALLINT NOT NULL,
    headlines JSONB NOT NULL,
    claimed_at TIMESTAMPTZ,
    calls SMALLINT NOT NULL DEFAULT 0,
    decided_at TIMESTAMPTZ,
    decision TEXT CHECK (decision IN ('send', 'wait', 'skip', 'unavailable')),
    reason TEXT,
    evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    PRIMARY KEY (signal_id, attempt),
    FOREIGN KEY (signal_id, attempt)
        REFERENCES advisor_signal_shadow_reviews(signal_id, attempt) ON DELETE CASCADE
);
