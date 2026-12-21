-- All new account processing is opt-in. No existing trade is migrated.
CREATE SEQUENCE IF NOT EXISTS advisor_epoch;
CREATE TABLE IF NOT EXISTS advisor_profiles (
  uid BIGINT PRIMARY KEY REFERENCES user_profiles(telegram_user_id) ON DELETE CASCADE,
  epoch BIGINT NOT NULL DEFAULT nextval('advisor_epoch'),
  prefs JSONB NOT NULL DEFAULT '{}',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS advisor_turns (
  id BIGSERIAL PRIMARY KEY, uid BIGINT NOT NULL REFERENCES advisor_profiles(uid) ON DELETE CASCADE,
  request_id TEXT NOT NULL, origin TEXT NOT NULL, question TEXT NOT NULL, answer TEXT,
  kind TEXT, model TEXT, created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
  claimed_at TIMESTAMPTZ, finished_at TIMESTAMPTZ, delivered_at TIMESTAMPTZ,
  UNIQUE(uid, request_id)
);
CREATE INDEX IF NOT EXISTS advisor_pending ON advisor_turns(id) WHERE finished_at IS NULL;
CREATE INDEX IF NOT EXISTS advisor_recent ON advisor_turns(uid,id DESC);
CREATE TABLE IF NOT EXISTS advisor_cache (
  name TEXT PRIMARY KEY, data JSONB NOT NULL, at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS advisor_accounts (
  uid BIGINT PRIMARY KEY REFERENCES advisor_profiles(uid) ON DELETE CASCADE,
  snapshot JSONB, as_of TIMESTAMPTZ, failed_since TIMESTAMPTZ, history_at TIMESTAMPTZ,
  history_from TIMESTAMPTZ, history_error BOOLEAN DEFAULT false,
  dirty BOOLEAN NOT NULL DEFAULT true, next_sync TIMESTAMPTZ NOT NULL DEFAULT now(),
  conditions JSONB NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS advisor_records (
  uid BIGINT NOT NULL REFERENCES advisor_accounts(uid) ON DELETE CASCADE,
  category TEXT NOT NULL, ref TEXT NOT NULL, ts BIGINT NOT NULL, fields JSONB NOT NULL,
  PRIMARY KEY(uid,category,ref)
);
CREATE INDEX IF NOT EXISTS advisor_dates ON advisor_records(uid,category,ts DESC);
CREATE TABLE IF NOT EXISTS advisor_events (
  id BIGSERIAL PRIMARY KEY, uid BIGINT NOT NULL REFERENCES advisor_profiles(uid) ON DELETE CASCADE,
  event_key TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(), expires TIMESTAMPTZ NOT NULL,
  next_try TIMESTAMPTZ NOT NULL DEFAULT now(), attempts INT NOT NULL DEFAULT 0, sent TIMESTAMPTZ,
  UNIQUE(uid,event_key)
);
CREATE INDEX IF NOT EXISTS advisor_due ON advisor_events(next_try) WHERE sent IS NULL;
CREATE TABLE IF NOT EXISTS advisor_meter (
  day DATE NOT NULL DEFAULT CURRENT_DATE, uid BIGINT NOT NULL, kind TEXT NOT NULL,
  units INTEGER NOT NULL, PRIMARY KEY(day,uid,kind)
);
