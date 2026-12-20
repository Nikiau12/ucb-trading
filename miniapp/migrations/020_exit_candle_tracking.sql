-- Exclusive end of the contiguous 1m history checked after entry.
-- A ticker poll alone never certifies any minute. Existing open signals
-- start from their confirmed entry or TP1 on the first worker pass.
ALTER TABLE signal_lifecycle
    ADD COLUMN IF NOT EXISTS exit_path_checked_until TIMESTAMPTZ;
