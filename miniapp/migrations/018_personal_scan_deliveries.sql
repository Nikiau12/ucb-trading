-- A market idea can be reused. A send attempt is owned by a single recipient.
CREATE TABLE IF NOT EXISTS personal_scan_deliveries (
    telegram_user_id BIGINT NOT NULL,
    signal_id BIGINT NOT NULL REFERENCES signals(id) ON DELETE CASCADE,
    decision_time BIGINT NOT NULL,
    claimed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status TEXT NOT NULL DEFAULT 'claimed' CHECK (status IN ('claimed', 'sent', 'failed')),
    PRIMARY KEY (telegram_user_id, signal_id)
);

CREATE INDEX IF NOT EXISTS personal_scan_delivery_budget_idx
    ON personal_scan_deliveries (telegram_user_id, claimed_at);

CREATE UNIQUE INDEX IF NOT EXISTS personal_scanner_decision_key_idx
    ON signals (symbol, side, (strategy_metadata->>'version'), (strategy_metadata->>'decision_key'))
    WHERE source = 'personal_scanner';
