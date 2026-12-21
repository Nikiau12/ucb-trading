"""Shared subscription-scoped signal history for the Mini App and the assistant."""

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
