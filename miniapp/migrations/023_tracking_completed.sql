-- A finished signal can release its unique slot without recording a user exit.
-- Do not rewrite old tracking records or cancel final notifications.
ALTER TABLE user_trade_tracking DROP CONSTRAINT IF EXISTS user_trade_tracking_status_check;
ALTER TABLE user_trade_tracking ADD CONSTRAINT user_trade_tracking_status_check
    CHECK (status IN ('active','exited','completed'));
