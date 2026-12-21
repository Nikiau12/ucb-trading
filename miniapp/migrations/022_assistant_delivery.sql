ALTER TABLE advisor_turns ADD COLUMN IF NOT EXISTS send_after TIMESTAMPTZ NOT NULL DEFAULT now();
ALTER TABLE advisor_turns ADD COLUMN IF NOT EXISTS attempts INT NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS advisor_outgoing ON advisor_turns(uid,id)
WHERE origin IN ('telegram','voice') AND finished_at IS NOT NULL AND delivered_at IS NULL;
ALTER TABLE advisor_accounts ADD COLUMN IF NOT EXISTS retry_from TIMESTAMPTZ;
ALTER TABLE advisor_accounts ADD COLUMN IF NOT EXISTS retry_at TIMESTAMPTZ;
