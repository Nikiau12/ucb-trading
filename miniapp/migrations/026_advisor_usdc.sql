-- A separate cursor lets existing accounts backfill USDC without resetting USDT.
CREATE TABLE IF NOT EXISTS advisor_usdc_history (
    uid BIGINT PRIMARY KEY REFERENCES advisor_accounts(uid) ON DELETE CASCADE,
    history_at TIMESTAMPTZ,
    history_from TIMESTAMPTZ,
    history_error BOOLEAN NOT NULL DEFAULT false,
    retry_from TIMESTAMPTZ,
    retry_at TIMESTAMPTZ
);
