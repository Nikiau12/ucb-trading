"""Isolated admission and durable send attempts for automatic setups."""
from datetime import timezone

from miniapp import signal_preferences
from miniapp.signal_markets import PERSONAL_SCANNER_SOURCE


def claim(connection, user_id, signal_id, *, now, daily_limit, block_limit, open_statuses,
          reuse_seconds, levels_are_similar, alert_is_allowed):
    # Use the same recipient lock as trade tracking. No other account's
    # active setup, allowance or recent delivery is consulted.
    connection.execute("SELECT pg_advisory_xact_lock(20261107, hashtext(%s))", (str(user_id),))
    notice = connection.execute(
        """SELECT s.symbol, s.side, s.entry, s.stop, s.tp1, s.tp2,
                  s.strategy_metadata->>'signal_time'
           FROM signals s JOIN signal_lifecycle l ON l.signal_id = s.id
           WHERE s.id = %s AND s.source = %s AND l.status = 'waiting_entry'
             AND l.entry_expires_at > NOW()
           FOR SHARE OF l""",
        (signal_id, PERSONAL_SCANNER_SOURCE),
    ).fetchone()
    if not notice:
        return False
    symbol, side, entry, stop, tp1, tp2, decision = notice
    preferences = connection.execute(
        "SELECT signal_preferences, signal_groups FROM user_profiles WHERE telegram_user_id = %s",
        (user_id,),
    ).fetchone()
    selection, legacy_groups = preferences if preferences else (None, None)
    if selection is None or symbol not in signal_preferences.PILOT_SYMBOLS or not signal_preferences.matches(
        symbol, side, selection, legacy_groups,
    ):
        return False

    history = connection.execute(
        """WITH deliveries AS (
               SELECT signal_id, granted_at AS seen_at, TRUE AS holds_slot
               FROM user_signal_access WHERE telegram_user_id = %s
               UNION ALL
               SELECT signal_id, claimed_at, status <> 'failed'
               FROM personal_scan_deliveries WHERE telegram_user_id = %s
               UNION ALL
               SELECT signal_id, joined_at, TRUE
               FROM user_trade_tracking WHERE telegram_user_id = %s AND status = 'active'
           ), mine AS (
               SELECT signal_id, MAX(seen_at) AS seen_at, bool_or(holds_slot) AS holds_slot
               FROM deliveries GROUP BY signal_id
           )
           SELECT s.side, s.entry, s.stop, s.tp1, s.tp2, EXTRACT(EPOCH FROM m.seen_at),
                  CASE WHEN t.status = 'exited' OR NOT m.holds_slot THEN NULL ELSE l.status END
           FROM mine m JOIN signals s ON s.id = m.signal_id
           JOIN signal_lifecycle l ON l.signal_id = s.id
           LEFT JOIN user_trade_tracking t ON t.signal_id = s.id AND t.telegram_user_id = %s
           WHERE s.symbol = %s AND (
               m.seen_at >= NOW() - (%s * INTERVAL '1 second') OR l.status = ANY(%s)
           )
           ORDER BY m.seen_at DESC, s.id DESC""",
        (user_id, user_id, user_id, user_id, symbol, reuse_seconds, sorted(open_statuses)),
    ).fetchall()
    levels = {"entry": entry, "stop": stop, "tp1": tp1, "tp2": tp2}
    for index, (old_side, *prices, seen_at, old_status) in enumerate(history):
        if old_status in open_statuses:
            return False
        old = dict(zip(("entry", "stop", "tp1", "tp2"), prices))
        if index == 0 and not alert_is_allowed(
            {**old, "side": old_side, "ts": seen_at}, side, levels, now.timestamp(),
        ):
            return False
        if (now.timestamp() - float(seen_at) < reuse_seconds and old_side == side
                and levels_are_similar(old, levels)):
            return False

    decision = int(decision)
    day = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    daily_count, block_count = connection.execute(
        """SELECT COUNT(*), COUNT(*) FILTER (WHERE decision_time = %s)
           FROM (
               SELECT decision_time FROM personal_scan_deliveries
               WHERE telegram_user_id = %s AND claimed_at >= %s AND status <> 'failed'
               UNION ALL
               SELECT COALESCE((s.strategy_metadata->>'signal_time')::bigint,
                               (EXTRACT(EPOCH FROM a.granted_at)::bigint / 14400) * 14400)
               FROM user_signal_access a JOIN signals s ON s.id = a.signal_id
               WHERE a.telegram_user_id = %s AND a.granted_at >= %s AND s.source = 'scanner'
           ) AS user_attempts""",
        (decision, user_id, day, user_id, day),
    ).fetchone()
    if daily_count >= daily_limit or block_count >= block_limit(decision, daily_count, block_count):
        return False
    return connection.execute(
        """INSERT INTO personal_scan_deliveries (telegram_user_id, signal_id, decision_time)
           VALUES (%s, %s, %s) ON CONFLICT DO NOTHING RETURNING signal_id""",
        (user_id, signal_id, decision),
    ).fetchone() is not None


def finish(connection, user_id, signal_id, *, sent):
    # An ambiguous Telegram response is not retried for the same notification.
    # Sending and acknowledgement can't be committed atomically across systems.
    result = connection.execute(
        """UPDATE personal_scan_deliveries SET status = %s
           WHERE telegram_user_id = %s AND signal_id = %s AND status = 'claimed'
           RETURNING signal_id""",
        ("sent" if sent else "failed", user_id, signal_id),
    ).fetchone()
    if sent and result:
        connection.execute(
            """INSERT INTO user_signal_access (telegram_user_id, signal_id)
               VALUES (%s, %s) ON CONFLICT DO NOTHING""",
            (user_id, signal_id),
        )
    return result is not None
