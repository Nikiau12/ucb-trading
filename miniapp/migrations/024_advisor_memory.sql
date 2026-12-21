-- A reset must not import forgotten conversations or old trades on the next sync.
ALTER TABLE advisor_profiles ADD COLUMN IF NOT EXISTS context_after BIGINT NOT NULL DEFAULT 0;
ALTER TABLE advisor_profiles ADD COLUMN IF NOT EXISTS learn_after BIGINT NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS advisor_memories (
  id BIGSERIAL PRIMARY KEY,
  uid BIGINT NOT NULL REFERENCES advisor_profiles(uid) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('goal','habit','mistake','note')),
  body TEXT NOT NULL CHECK (char_length(body) BETWEEN 1 AND 300),
  saved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(uid,body)
);

-- Rebuildable daily counts only. No individual trade ids, balances or order data.
CREATE TABLE IF NOT EXISTS advisor_memory_days (
  uid BIGINT NOT NULL REFERENCES advisor_accounts(uid) ON DELETE CASCADE,
  day INTEGER NOT NULL,
  coin TEXT NOT NULL,
  side TEXT NOT NULL,
  counts JSONB NOT NULL,
  PRIMARY KEY(uid,day,coin,side)
);
