"""Verify personal scan admission and access against disposable PostgreSQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import psycopg
from psycopg.types.json import Jsonb
import pytest

from miniapp import app as miniapp, tracking
from miniapp.signal_markets import PERSONAL_SCANNER_SOURCE
from test_group_database import database, new_plan
from trading import state


BTC, ETH = "BTC_USDT", "ETH_USDT"
A, B, C = 60401, 60402, 60403
H = 4 * 3600


def prefs(connection, uid, *, long=(), short=()):
    connection.execute(
        """INSERT INTO user_profiles (telegram_user_id, signal_preferences)
           VALUES (%s, %s) ON CONFLICT (telegram_user_id) DO UPDATE
           SET signal_preferences = EXCLUDED.signal_preferences""",
        (uid, Jsonb({"long": list(long), "short": list(short)})),
    )


def idea(symbol, side, *, key=None, move=0):
    plan = new_plan(symbol)
    now = int(datetime.now(timezone.utc).timestamp())
    if side == "short":
        plan["primary"].update(side="short", entry=98, stop=103,
                               tps=[{"price": 90, "pct": .5}, {"price": 86, "pct": .5}])
    if move:
        for k in ("entry", "stop"):
            plan["primary"][k] += move
        for target in plan["primary"]["tps"]:
            target["price"] += move
        plan["price"] += move
    plan["strategy"]["signal_time"] = now // H * H
    if key:
        plan["strategy"]["decision_key"] = key
    return plan


def save(plan):
    return state.save_signal(plan, plan["symbol"], plan["primary"]["side"], 1, source=PERSONAL_SCANNER_SOURCE)


def deliver(uid, sid):
    assert state.claim_personal_scan_delivery(uid, sid)
    assert state.finish_personal_scan_delivery(uid, sid, True)


def test_two_shorts_and_a_long_get_separate_access_and_no_duplicate(database, monkeypatch):
    url, legacy = database
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    with psycopg.connect(url) as conn:
        prefs(conn, A, short=[BTC])
        prefs(conn, B, short=[BTC])
        prefs(conn, C, long=[BTC])
        conn.execute("UPDATE signals SET source = 'manual' WHERE id = %s", (legacy,))
    short_plan = idea(BTC, "short", key="short-shared-market")
    sid, lid = save(short_plan), save(idea(BTC, "long"))
    assert sid and lid and sid != lid
    assert save(short_plan) == sid
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: state.claim_personal_scan_delivery(A, sid), range(2)))
    assert sorted(claims) == [False, True]
    assert state.finish_personal_scan_delivery(A, sid, True)
    deliver(B, sid)
    deliver(C, lid)
    assert not state.claim_personal_scan_delivery(C, sid)
    assert not state.claim_personal_scan_delivery(A, lid)
    assert not state.claim_personal_scan_delivery(B, sid)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT telegram_user_id, signal_id FROM user_signal_access ORDER BY 1").fetchall() == [
            (A, sid), (B, sid), (C, lid),
        ]
        assert [r[0] for r in conn.execute(miniapp.PAID_SIGNALS_SQL, (C, [BTC], [])).fetchall()] == [lid]
        assert conn.execute(miniapp.REQUESTED_SIGNAL_SQL, (C, sid)).fetchone() is None
        conn.execute("INSERT INTO subscriptions (telegram_user_id, paid_until) VALUES (%s, NOW()+INTERVAL '1 day')", (C,))
        with pytest.raises(tracking.TrackingError, match="signal_not_available"):
            tracking.set_tracking(conn, C, sid, True)
        assert tracking.set_tracking(conn, C, lid, True)["tracking_status"] == "active"
    monkeypatch.delenv("UCB_DIRECTION_PILOT")
    assert {sid, lid} <= {row["id"] for row in state.load_trackable_signals()}


def test_open_setup_blocks_only_its_recipient_and_no_pending_can_be_picked_up_twice(database, monkeypatch):
    url, _ = database
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    with psycopg.connect(url) as conn:
        prefs(conn, A, short=[BTC])
        prefs(conn, B, short=[BTC])
        prefs(conn, C, long=[BTC])
    deliver(A, save(idea(BTC, "short")))
    second_short = save(idea(BTC, "short", move=10))
    assert second_short and not state.claim_personal_scan_delivery(A, second_short)
    deliver(B, second_short)
    deliver(C, save(idea(BTC, "long")))


def test_personal_budget_pausing_and_failed_attempt_stay_per_user(database, monkeypatch):
    url, _ = database
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    monkeypatch.setattr(state, "MAX_SCANNER_SIGNALS_PER_UTC_DAY", 1)
    with psycopg.connect(url) as conn:
        prefs(conn, A, short=[BTC, ETH])
        prefs(conn, B, short=[ETH])
        prefs(conn, C, short=[ETH])
    deliver(A, save(idea(BTC, "short")))
    eth = save(idea(ETH, "short"))
    assert not state.claim_personal_scan_delivery(A, eth)
    deliver(B, eth)
    with psycopg.connect(url) as conn:
        prefs(conn, C)
    assert not state.claim_personal_scan_delivery(C, eth)
    with psycopg.connect(url) as conn:
        prefs(conn, C, short=[ETH])
    assert state.claim_personal_scan_delivery(C, eth)
    assert state.finish_personal_scan_delivery(C, eth, False)
    assert not state.claim_personal_scan_delivery(C, eth)
    with psycopg.connect(url) as conn:
        assert conn.execute(miniapp.REQUESTED_SIGNAL_SQL, (C, eth)).fetchone() is None
        assert conn.execute(
            "SELECT status FROM personal_scan_deliveries WHERE telegram_user_id=%s AND signal_id=%s",
            (C, eth),
        ).fetchone() == ("failed",)
