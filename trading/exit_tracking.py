"""Reconcile confirmed positions with closed BingX minutes before the live quote."""

import math
from datetime import datetime, timedelta, timezone

from trading.signal_updates import _level_transition, advance_lifecycle


MINUTE = timedelta(minutes=1)
EXIT_STATUSES = frozenset({"active", "tp1_reached"})


def _minute(at: datetime) -> datetime:
    return at.astimezone(timezone.utc).replace(second=0, microsecond=0)


def exit_window(signal: dict, now: datetime) -> tuple[datetime, datetime]:
    """Half-open range of whole minutes due, including the trigger minute."""
    activated = signal.get("tp1_hit_at") or signal.get("entry_hit_at")
    end = _minute(min(now, signal.get("holding_expires_at") or now))
    start = signal.get("exit_path_checked_until") or _minute(activated or now)
    return start, end


def _index_minutes(candles: list[dict]) -> dict:
    # Missing, malformed or conflicting data breaks continuity. The next poll
    # must fetch the gap again before applying any later price or expiry.
    indexed = {}
    for row in candles:
        try:
            stamp = int(row["time"])
            high, low, close = (float(row[key]) for key in ("high", "low", "close"))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if not (0 < low <= close <= high and math.isfinite(high)):
            continue
        prices = high, low, close
        indexed[stamp] = prices if indexed.get(stamp, prices) == prices else None
    return indexed


def track_exits(signal: dict, candles: list[dict], price, now: datetime) -> dict:
    """Advance only from the locked, already confirmed state, never re-enter."""
    cursor, end = exit_window(signal, now)
    indexed = _index_minutes(candles)
    status = signal["status"]
    result = {"events": [], "checked_minutes": 0}

    def apply(outcome, at):
        nonlocal status
        status = outcome["status"]
        for event in outcome["events"]:
            result["events"].append(event)
            key = {
                "tp1_reached": "tp1_hit_at", "tp2_reached": "tp2_hit_at",
                "stop_reached": "stop_hit_at", "expired": "expired_at",
            }[event]
            result[key] = at

    entry_at, tp1_at = signal.get("entry_hit_at"), signal.get("tp1_hit_at")
    while cursor < end and status in EXIT_STATUSES:
        prices = indexed.get(int(cursor.timestamp()))
        if prices is None:
            break
        high, low, close = prices
        at = cursor
        cursor += MINUTE
        result["checked_minutes"] += 1
        if entry_at and at < entry_at:
            # Extremes can predate an intraminute entry. Only the close is
            # definitely after it.
            high = low = close
            at = cursor
        elif tp1_at and (at < tp1_at or (at == tp1_at and not signal.get("exit_path_checked_until"))):
            # TP2 was already a valid target before TP1. Break-even wasn't
            # active yet, so don't mistake an earlier retracement for an exit.
            # A legacy replay dates TP1 at the start of the triggering bar.
            # A verified close instead belongs to the end of the previous bar.
            if signal["side"].upper() == "LONG":
                low = close
            else:
                high = close
            at = cursor
        apply(_level_transition(signal, status, high, low), at)
        if status == "tp1_reached":
            # A close back through entry proves a retracement after TP1.
            # An unordered low/high in the same bar alone cannot prove it.
            apply(_level_transition(signal, status, close, close), cursor)

    pending = status in EXIT_STATUSES and cursor < end
    if status in EXIT_STATUSES and not pending:
        apply(advance_lifecycle({**signal, "status": status}, price, now), now)
    return {
        **result, "status": status, "exit_path_checked_until": cursor,
        "exit_path_pending": pending,
    }
