-- AI review is local to this experiment. No signal or delivery state is written.
CREATE TABLE advisor_signal_shadow_reviews (
    signal_id BIGINT NOT NULL REFERENCES signals(id) ON DELETE CASCADE,
    attempt SMALLINT NOT NULL CHECK (attempt BETWEEN 1 AND 3),
    started_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    next_check_at TIMESTAMPTZ NOT NULL DEFAULT NOW() + INTERVAL '90 seconds',
    decided_at TIMESTAMPTZ,
    decision TEXT CHECK (decision IN ('send', 'wait', 'skip', 'unavailable')),
    reason TEXT,
    evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    context JSONB,
    model TEXT,
    PRIMARY KEY (signal_id, attempt)
);

CREATE VIEW advisor_signal_shadow_candidates AS
SELECT DISTINCT ON (s.symbol, s.side, s.strategy_metadata->>'version', s.strategy_metadata->>'decision_key')
       s.id AS signal_id, s.symbol, s.side, s.created_at, s.price, s.entry, s.stop, s.tp1, s.tp2,
       s.strategy_metadata, l.entry_expires_at, l.entry_hit_at, l.status, l.updated_at
FROM signals s
JOIN signal_lifecycle l ON l.signal_id = s.id
JOIN schema_migrations m ON m.version = '027_advisor_signal_shadow.sql' AND s.created_at >= m.applied_at
WHERE s.symbol IN ('BTC_USDT', 'ETH_USDT', 'SOL_USDT')
  AND s.source IN ('scanner', 'personal_scanner')
  AND s.strategy_metadata->>'decision_key' IS NOT NULL
ORDER BY s.symbol, s.side, s.strategy_metadata->>'version', s.strategy_metadata->>'decision_key',
         s.created_at, s.id;
