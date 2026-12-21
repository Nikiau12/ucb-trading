"""Shared subscription-scoped signal history for the Mini App and the assistant."""

# The user's opt-in survives long enough for the final Telegram notification.
# Only a live signal may bypass group filters and the normal feed limit.
TRACKING_SQL = """
SELECT t.signal_id,
       CASE WHEN t.status='active' AND l.status IN ('waiting_entry','active','tp1_reached')
              THEN 'active'
            WHEN t.status='active' THEN 'completed' ELSE t.status END,
       t.execution_state
FROM user_trade_tracking t LEFT JOIN signal_lifecycle l ON l.signal_id=t.signal_id
WHERE t.telegram_user_id=%s
"""

PAID_SIGNALS_SQL = """
WITH mine AS (
    SELECT s.*
    FROM signals s
    JOIN user_signal_access a ON a.signal_id = s.id
    WHERE a.telegram_user_id = %s
      AND s.source NOT IN ('scanner', 'spike', 'smc', 'scalp')
)
SELECT id, symbol, side, confidence, price, entry, stop, tp1, tp2,
       price_unit, contract_size, vol_unit, min_vol, max_vol, max_leverage, min_notional,
       created_at, source, reason, regime, timeframe, strategy_metadata
FROM (
    SELECT id, symbol, side, confidence, price, entry, stop, tp1, tp2,
           price_unit, contract_size, vol_unit, min_vol, max_vol, max_leverage, min_notional,
           created_at, source, reason, regime, timeframe, strategy_metadata
    FROM signals shared
    WHERE source = 'scanner'
      AND UPPER(symbol) ~ '(_USDT|/USDT)(:USDT)?$'
      AND NOT EXISTS (
          SELECT 1 FROM mine p
          WHERE p.source = 'personal_scanner' AND p.symbol = shared.symbol AND p.side = shared.side
            AND p.strategy_metadata->>'version' = shared.strategy_metadata->>'version'
            AND p.strategy_metadata->>'decision_key' = shared.strategy_metadata->>'decision_key'
      )
    UNION
    SELECT s.id, s.symbol, s.side, s.confidence, s.price, s.entry,
           s.stop, s.tp1, s.tp2, s.price_unit, s.contract_size, s.vol_unit,
           s.min_vol, s.max_vol, s.max_leverage, s.min_notional, s.created_at, s.source,
           s.reason, s.regime, s.timeframe, s.strategy_metadata
    FROM mine s
    WHERE UPPER(s.symbol) ~ '(_USDT|/USDT)(:USDT)?$'
) history
WHERE symbol = ANY(%s) OR id = ANY(%s)
ORDER BY created_at DESC
LIMIT 30
"""
