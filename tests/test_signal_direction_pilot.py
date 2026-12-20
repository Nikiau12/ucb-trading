import asyncio
import logging
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from core import background_loops
from miniapp import app as miniapp, groups, signal_preferences
from miniapp.signal_markets import PERSONAL_SCANNER_SOURCE
from test_miniapp import _signed_init_data
from test_notification_delivery import _DeliveryState, _Notifier, _update
from test_group_rollout import NOW, raw_plan, snapshot
from trading import btc_breakdown, group_plan, scanner, state
from trading.notification_delivery import deliver_pending_signal_updates


BTC, ETH, SOL = signal_preferences.PILOT_SYMBOLS
PAUSED = {"long": [], "short": []}
TOKEN = "local-test-token-not-a-telegram-credential"


@pytest.fixture
def demo(monkeypatch):
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    monkeypatch.setattr(miniapp, "DEMO_MODE", True)
    monkeypatch.setattr(miniapp, "DATABASE_URL", "")
    monkeypatch.setattr(miniapp, "BOT_TOKEN", "")
    monkeypatch.setattr(miniapp, "demo_signal_preferences", {})
    monkeypatch.setattr(miniapp, "rate_limiter", miniapp.SlidingWindowLimiter())
    with TestClient(miniapp.app) as client:
        yield client


def test_demo_form_persists_selection_on_profile_reload(demo, monkeypatch):
    path = "/api/settings"
    assert demo.get("/api/me").json()["signal_preferences"] is None
    assert demo.get("/api/me").json()["signal_direction_pilot"] is True
    chosen = {"long": [BTC, ETH], "short": [SOL]}
    response = demo.patch(path, json={"signal_preferences": chosen})
    assert response.status_code == 200 and response.json()["signal_preferences"] == chosen
    assert demo.get("/api/me").json()["signal_preferences"] == chosen
    assert demo.patch(path, json={"signal_preferences": {**chosen, "long": ["DOT_USDT"]}}).status_code == 422
    assert demo.patch(path, json={"signal_preferences": {"long": [BTC]}}).status_code == 422
    assert demo.get("/api/me").json()["signal_preferences"] == chosen
    assert demo.patch(path, json={"signal_preferences": PAUSED}).status_code == 200
    assert demo.get("/api/me").json()["signal_preferences"] == PAUSED
    assert demo.patch(path, json={"signal_preferences": None}).status_code == 200
    assert demo.get("/api/me").json()["signal_preferences"] is None
    monkeypatch.delenv("UCB_DIRECTION_PILOT")
    assert demo.get("/api/me").json()["signal_direction_pilot"] is False
    assert demo.patch(path, json={"signal_preferences": chosen}).status_code == 404


class ProfileStore:
    """Test double for Postgres at the query boundary; starts no service."""

    def __init__(self):
        self.rows = {}
        self.demand_reads = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def cursor(self):
        return self

    def commit(self):
        pass

    def execute(self, sql, args):
        sql = " ".join(sql.split())
        if sql.startswith("INSERT INTO user_profiles "):
            self.rows.setdefault(args[0], {"signal_groups": None, "signal_preferences": None})
        elif sql.startswith("UPDATE user_profiles SET signal_preferences = %s,"):
            value, uid = args
            self.rows[uid]["signal_preferences"] = value.obj if value is not None else None
        elif sql.startswith("SELECT signal_preferences, signal_groups FROM "):
            row = self.rows.get(args[0])
            result = (row["signal_preferences"], row["signal_groups"]) if row else None
            return SimpleNamespace(fetchone=lambda: result)
        elif sql.startswith("SELECT telegram_user_id, signal_preferences, signal_groups FROM "):
            ids = tuple(args[0])
            self.demand_reads.append(ids)
            return SimpleNamespace(fetchall=lambda: [
                (uid, self.rows[uid]["signal_preferences"], self.rows[uid]["signal_groups"])
                for uid in ids if uid in self.rows
            ])
        elif sql.startswith("SELECT signal_groups FROM "):
            row = self.rows.get(args[0])
            return SimpleNamespace(fetchone=lambda: (row["signal_groups"],) if row else None)
        else:
            raise AssertionError("Unexpected test query: " + sql)


@pytest.fixture
def signed_pilot(monkeypatch):
    profiles = ProfileStore()
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    for base in ("BTC", "ETH", "SOL"):
        monkeypatch.delenv(f"BINGX_{base}_SIGNAL_MODE", raising=False)
    monkeypatch.delenv(btc_breakdown.ENABLE_ENV, raising=False)
    monkeypatch.setattr(miniapp, "DATABASE_URL", "test-only")
    monkeypatch.setattr(miniapp, "DEMO_MODE", False)
    monkeypatch.setattr(miniapp, "BOT_TOKEN", TOKEN)
    monkeypatch.setattr(miniapp, "init_db", lambda: None)
    monkeypatch.setattr(state, "DATABASE_URL", "test-only")
    monkeypatch.setattr(state.psycopg, "connect", lambda *_: profiles)
    with TestClient(miniapp.app) as client:
        yield client, profiles


def save(client, user, selection):
    header = _signed_init_data(TOKEN, {"id": user, "first_name": "Pilot"})
    response = client.patch("/api/settings", headers={"X-Telegram-Init-Data": header},
                            json={"signal_preferences": selection})
    assert response.status_code == 200
    assert response.json()["signal_preferences"] == selection


def run_scan(monkeypatch, candidates, users, expected_directions, scan_impl=None, *, healthy=True,
             legacy_candidates=()):
    sent, granted, checked_balances, health, saves = [], [], [], [], []

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 8, 12, 6, tzinfo=tz)

    async def send(uid, _text, *, reply_markup):
        sent.append((int(uid), reply_markup))
        return True

    def finish(name, *, success, **details):
        health.append((name, success, details))
        raise asyncio.CancelledError()

    async def save_plan(plan, *_args, source):
        key = (plan["symbol"], plan["primary"]["side"])
        assert source == ("scanner" if key in legacy_keys else PERSONAL_SCANNER_SOURCE)
        saves.append((source, *key))
        return ids[key]

    claimed = set()

    def claim(uid, scope):
        if (uid, scope) in claimed:
            return False
        claimed.add((uid, scope))
        return True

    def finish_send(uid, scope, sent):
        if sent:
            granted.append((uid, scope))
        return True

    legacy_keys = {(symbol, side) for _, symbol, side in legacy_candidates}
    ids = {(symbol, side): sid for sid, symbol, side in [*candidates, *legacy_candidates]}
    plans = [{"test_id": sid, "symbol": symbol, "primary": {"side": side}}
             for sid, symbol, side in candidates]

    def scan(symbols, *, directions=None, **options):
        if directions is None:
            assert legacy_candidates and "DOT_USDT" in symbols
            legacy_plans = [{"test_id": sid, "symbol": symbol, "primary": {"side": side}}
                            for sid, symbol, side in legacy_candidates]
            checked = {plan["symbol"] for plan in legacy_plans}
            return legacy_plans + [{"symbol": symbol, "side": "skip", "reasons": ["group_no_setup:fixture"]}
                                   for symbol in symbols if symbol not in checked]
        assert symbols == list(expected_directions)
        assert directions == expected_directions
        if scan_impl:
            return scan_impl(symbols, directions=directions, **options)
        # Also return unrequested cases to exercise the worker's safety check.
        reported = set(plan["symbol"] for plan in plans)
        return plans + [{"symbol": symbol, "side": "skip", "reasons": ["group_no_setup:fixture"]}
                        for symbol in symbols if symbol not in reported]

    services = SimpleNamespace(
        logger=logging.getLogger("test-pilot"), refresh_recipients=lambda: None,
        core_plan=SimpleNamespace(VERSION="test"),
        sc=SimpleNamespace(scan_all=scan),
        TRADE_CFG={"default_risk_pct": 1, "default_lev": 10, "default_margin": "cross"},
        SCAN_CFG={"workers": 1}, _rank_actionable_plans=lambda ps: ps,
        _conf=lambda _: .8, _save_plan_signal=save_plan,
        notifier=SimpleNamespace(active_users=tuple(map(str, users)), paused_users=set(), send_message_to_user=send),
        render_unpriced_signal=lambda *_args, **_kwargs: "test signal",
        get_lang=lambda _: "ru", _with_signal_identity=lambda text, *_: text,
        _alert_keyboard=lambda signal_id, _: signal_id,
        st=SimpleNamespace(
            scanner_budget_counts=lambda *_args, **_kwargs: (0, 0),
            MAX_SCANNER_SIGNALS_PER_UTC_DAY=10, scanner_block_limit=lambda *_: 10,
            should_send_alert=lambda symbol, side, *_: (symbol, side) in legacy_keys,
            user_accepts_signal=state.user_accepts_signal,
            load_scanner_scopes=state.load_scanner_scopes,
            claim_personal_scan_delivery=claim, finish_personal_scan_delivery=finish_send,
            refresh_user_balance=lambda uid: checked_balances.append(uid) or 0,
            get_user_settings=lambda _: {}, grant_signal_access=lambda uid, sid: granted.append((uid, sid)),
            should_persist_sent_marker=lambda n: n > 0,
            mark_sent=lambda symbol, side, *_: (symbol, side) in legacy_keys or pytest.fail("Global cooldown leaked"),
            record_scan_run=lambda *_: True, record_runtime_health=finish,
        ),
    )
    with monkeypatch.context() as m:
        m.setattr(background_loops, "datetime", FixedClock)

        async def no_wait(_):
            pass

        m.setattr(background_loops.asyncio, "sleep", no_wait)
        asyncio.run(background_loops.bind_background_loops(services).plan_scanner_loop())
    assert health and health[0][1] is healthy
    if healthy:
        details = health[0][2]["details"]
        assert details.get("personal_scan", details)["requested_directions"] == expected_directions
    else:
        assert not saves
    assert all(side in expected_directions[symbol] for source, symbol, side in saves if source == PERSONAL_SCANNER_SOURCE)
    assert granted == sent
    assert checked_balances == [uid for uid, _ in sent]
    return sent


def test_signed_settings_route_to_four_users_and_recheck_after_update(signed_pilot, monkeypatch):
    client, profiles = signed_pilot
    users = (91001, 91002, 91003, 91004)
    selections = (
        {"long": [BTC], "short": []}, {"long": [], "short": [BTC]},
        {"long": [ETH], "short": [SOL]}, PAUSED,
    )
    assert client.patch("/api/settings", json={"signal_preferences": selections[0]}).status_code == 401
    for uid, selection in zip(users, selections):
        save(client, uid, selection)
    # Exercise both the demand handed to the engine and the last-mile filter.
    cases = [(1, BTC, "long"), (2, BTC, "short"), (3, ETH, "long"), (4, ETH, "short"),
             (5, SOL, "long"), (6, SOL, "short"), (7, "DOT_USDT", "long"), (8, "SUI_USDT", "short")]
    demand = {BTC: ("long", "short"), ETH: ("long",), SOL: ("short",)}
    assert run_scan(monkeypatch, cases, users, demand) == [(users[0], 1), (users[1], 2), (users[2], 3), (users[2], 6)]
    save(client, users[0], {"long": [], "short": [ETH]})
    demand = {BTC: ("short",), ETH: ("long", "short"), SOL: ("short",)}
    assert run_scan(monkeypatch, [(9, BTC, "long"), (10, ETH, "short")], users, demand) == [(users[0], 10)]
    assert profiles.rows[users[1]]["signal_preferences"] == selections[1]
    assert profiles.demand_reads == [users, users]


def test_saved_user_choices_drive_real_scanner_with_stub_quotes(signed_pilot, monkeypatch):
    client, profiles = signed_pilot
    a, b, c, paused, inactive = range(92001, 92006)
    for uid, matrix in (
        (a, {"long": [], "short": [ETH]}), (b, {"long": [SOL], "short": []}),
        (c, {"long": [], "short": [ETH]}), (paused, PAUSED), (inactive, {"long": [BTC], "short": []}),
    ):
        save(client, uid, matrix)
    markets, candidates, benchmarks = [], [], []

    def quote(symbol):
        markets.append(symbol)
        row = snapshot(symbol)
        if symbol == ETH:
            row["ticker"]["data"]["lastPrice"] = 101
        return row

    def history(symbol, *_):
        benchmarks.append(symbol)
        return []

    def candidate(symbol, side, *_args, **_kwargs):
        candidates.append((symbol, side))
        return raw_plan(symbol, side)

    monkeypatch.setattr(group_plan.time, "time", lambda: NOW)
    monkeypatch.setattr(group_plan, "candidate", candidate)
    monkeypatch.setattr(group_plan, "history", history)
    monkeypatch.setattr(scanner.snap, "build_group_snapshot", quote)
    monkeypatch.setattr(scanner.snap, "cached_futures_all_tickers",
                        lambda: pytest.fail("No full-market ticker request in the pilot"))
    demanded = {ETH: ("short",), SOL: ("long",)}
    sent = run_scan(monkeypatch, [(11, ETH, "short"), (12, SOL, "long")], (a, b, c, paused),
                    demanded, scan_impl=scanner.scan_all)
    assert set(sent) == {(a, 11), (c, 11), (b, 12)} and len(sent) == 3
    assert sorted(markets) == sorted(demanded)
    assert sorted(candidates) == [(ETH, "short"), (SOL, "long")]
    assert set(benchmarks) <= {BTC, ETH, SOL}
    assert profiles.demand_reads == [(a, b, c, paused)]


def test_all_paused_no_scan_and_no_quotes(signed_pilot, monkeypatch):
    client, _ = signed_pilot
    save(client, 91001, PAUSED)
    save(client, 91002, PAUSED)
    assert run_scan(monkeypatch, [], (91001, 91002), {},
                    scan_impl=lambda *_a, **_k: pytest.fail("A paused cohort must not call the scanner")) == []


def test_legacy_recipients_keep_their_scanner_when_personal_choice_is_available(signed_pilot, monkeypatch):
    client, _ = signed_pilot
    opted_in, legacy, paused = 91001, 91002, 91003
    save(client, opted_in, {"long": [BTC], "short": []})
    save(client, legacy, None)
    save(client, paused, PAUSED)
    assert run_scan(monkeypatch, [(1, BTC, "long")], (opted_in, legacy, paused), {BTC: ("long",)},
                    legacy_candidates=[(2, "DOT_USDT", "short")]) == [(legacy, 2), (opted_in, 1)]


def test_preference_read_error_does_not_fall_back_to_wider_scan(signed_pilot, monkeypatch):
    def unavailable(*_):
        raise RuntimeError("Test database unavailable")

    monkeypatch.setattr(state.psycopg, "connect", unavailable)
    assert run_scan(monkeypatch, [], (91001,), {}, healthy=False,
                    scan_impl=lambda *_a, **_k: pytest.fail("No scan with unavailable preferences")) == []


def test_reset_preserves_the_legacy_group_preference(signed_pilot, monkeypatch):
    client, profiles = signed_pilot
    uid = 91001
    save(client, uid, PAUSED)
    profiles.rows[uid]["signal_groups"] = [groups.classify(BTC)]
    assert not state.user_accepts_signal(uid, BTC, "long")
    save(client, uid, None)
    assert state.user_accepts_signal(uid, BTC, "short")
    assert not state.user_accepts_signal(uid, "DOT_USDT", "long")
    save(client, uid, PAUSED)
    monkeypatch.delenv("UCB_DIRECTION_PILOT")
    assert state.user_accepts_signal(uid, BTC, "short")


def test_paused_profile_still_receives_a_tracked_trade_update(signed_pilot):
    client, _ = signed_pilot
    uid = 91001
    save(client, uid, PAUSED)
    assert not state.user_accepts_signal(uid, BTC, "long")
    notifier = _Notifier({str(uid): [True]})
    delivery_state = _DeliveryState([{**_update(uid), "symbol": BTC}])

    async def run():
        return await deliver_pending_signal_updates(
            asyncio.get_running_loop(), state=delivery_state, notifier=notifier,
            language_for_user=lambda _: "ru", open_setup_keyboard=lambda sid, _: sid,
        )

    assert asyncio.run(run()) == (1, 1)
    assert notifier.calls[0][0] == str(uid)
    assert "TP1" in notifier.calls[0][1]
