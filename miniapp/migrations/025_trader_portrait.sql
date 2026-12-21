-- Existing statements stay user-managed. No copies of trades or old conversations.
ALTER TABLE advisor_memories ADD COLUMN IF NOT EXISTS automatic BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE advisor_profiles ADD COLUMN IF NOT EXISTS portrait_scanned BOOLEAN NOT NULL DEFAULT false;
