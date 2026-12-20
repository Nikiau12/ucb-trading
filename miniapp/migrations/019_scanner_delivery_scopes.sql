-- 018 already protects the personal scanner. Keep scanner/manual sharing
-- their original decision key, without reserving that key across scopes.
-- Create the replacement before removing the old index in this transaction.
CREATE UNIQUE INDEX IF NOT EXISTS signals_shared_decision_unique
    ON signals ((strategy_metadata->>'version'), (strategy_metadata->>'decision_key'))
    WHERE source <> 'personal_scanner' AND strategy_metadata->>'decision_key' IS NOT NULL;
DROP INDEX IF EXISTS signals_group_decision_unique;

-- Telegram reachability is independent of subscriptions and market demand.
CREATE TABLE IF NOT EXISTS telegram_delivery_pauses (
    telegram_user_id BIGINT PRIMARY KEY,
    reason TEXT NOT NULL,
    paused_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
