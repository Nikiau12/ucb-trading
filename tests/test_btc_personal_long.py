"""Exercise real BTC candidates and opt-in delivery with no external orders or messages."""
import asyncio
from datetime import datetime, timezone

from fastapi.testclient import TestClient
import psycopg
import pytest
import requests

from core import background_loops
from miniapp import app as miniapp
from miniapp.signal_markets import PERSONAL_SCANNER_SOURCE
from test_group_database import database
from test_group_rollout import NOW, snapshot
from test_signal_direction_pilot import TOKEN, save
from trading import active_plan, btc_breakdown, group_plan, scanner, state
from trading.analytics.structure import Bar
from trading.group_labels import group_decision_explanation


BTC = btc_breakdown.SYMBOL
H = group_plan.FOUR_HOURS
OPTIONS = dict(deposit=300, risk_pct=2, lev=10, margin="cross")


class PublicMarket:
    def __init__(self, monkeypatch, now):
        self.now = now
        self.as_of = now // H * H
        count = 130 * 6
        start = self.as_of - count * H
        self.history = [
            Bar(start + i * H, p - .5, p + 1.4, p - 1.4, p, 100)
            for i in range(count) for p in (150 + i * .1,)
        ]
        self.price = self.history[-1].c
        self.crossed_entry = None
        monkeypatch.setattr(group_plan.time, "time", lambda: self.now)
        monkeypatch.setattr(group_plan, "_public", lambda: self)
        monkeypatch.setattr(group_plan, "history", self.closed_bars)
        monkeypatch.setattr(scanner.snap, "build_group_snapshot", self.snapshot)
        monkeypatch.setattr(scanner.snap, "cached_futures_all_tickers", lambda: None)

    def closed_bars(self, symbol, as_of, *_args):
        assert symbol == BTC and as_of == self.as_of
        return self.history

    def snapshot(self, symbol):
        assert symbol == BTC
        data = snapshot(symbol)
        data["ts"] = self.now * 1000
        data["ticker"]["data"]["lastPrice"] = self.price
        return data

    def futures_ticker(self, symbol):
        return self.snapshot(symbol)["ticker"]

    def http_get(self, path, params):
        assert path == "/openApi/swap/v2/quote/depth" and params["symbol"] == "BTC-USDT"
        return {"code": 0, "data": {"T": self.now * 1000,
                "bidsCoin": [[self.price - .01, 10_000]], "asksCoin": [[self.price + .01, 10_000]]}}

    def futures_kline(self, symbol, interval, limit):
        assert symbol == BTC and interval == "1m"
        rows = [{"time": t, "open": self.price, "high": self.price + .1,
                 "low": self.price - .1, "close": self.price, "volume": 100}
                for t in range(self.as_of, self.now + 1, 60)]
        assert len(rows) <= limit
        if self.crossed_entry is not None:
            rows[0]["high"] = self.crossed_entry
        return {"data": rows}


@pytest.fixture
def personal_btc_longs(monkeypatch):
    monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, active_plan.BTC_BREAKDOWN_WITH_PERSONAL_LONG)
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    monkeypatch.delenv(btc_breakdown.ENABLE_ENV, raising=False)


def test_actual_long_reaches_checks_only_in_personal_mode(personal_btc_longs, monkeypatch):
    market = PublicMarket(monkeypatch, NOW)
    assert active_plan.btc_signal_profile().endswith(":breakdown-with-personal-long")
    both = scanner.scan_all([BTC], directions={BTC: ("long", "short")}, workers=1, **OPTIONS)
    candidates = {row["requested_side"]: row for row in both}
    assert candidates["short"]["strategy"]["version"] == btc_breakdown.VERSION
    assert candidates["short"]["reasons"] == ["group_no_setup:daily_regime"]
    long = candidates["long"]
    primary = long["primary"]
    assert primary["side"] == "long"
    assert primary["stop"] < market.price < primary["entry"] < primary["tps"][0]["price"] < primary["tps"][1]["price"]
    assert long["strategy"]["timeframes"] == ["4h", "1d"]
    assert long["strategy"]["profitability_validated"] is False
    assert active_plan.prepare_for_publication(long, source=PERSONAL_SCANNER_SOURCE)
    for source in (None, "manual", "scanner"):
        assert active_plan.prepare_for_publication(long, source=source) is None
    assert active_plan.prepare_for_publication({**long, "requested_side": "short"},
                                               source=PERSONAL_SCANNER_SOURCE) is None
    manual = active_plan.make_plan(market.snapshot(BTC), **OPTIONS, market_checks=False, now=NOW)
    assert manual["side"] == "skip"
    assert "личных уведомлениях" in group_decision_explanation(manual, "ru")
    market.crossed_entry = primary["entry"]
    assert active_plan.prepare_for_publication(long, source=PERSONAL_SCANNER_SOURCE) is None


@pytest.mark.parametrize("use_old_mode", [False, True])
def test_rollback_does_not_scan_long(personal_btc_longs, monkeypatch, use_old_mode):
    if use_old_mode:
        monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, active_plan.BTC_BREAKDOWN_ONLY)
    else:
        monkeypatch.delenv("UCB_DIRECTION_PILOT")
    monkeypatch.setattr(scanner.snap, "build_group_snapshot", lambda _: pytest.fail("BTC long scanned while disabled"))
    rows = scanner.scan_all([BTC], directions={BTC: ("long",)}, workers=1, **OPTIONS)
    assert rows[0]["reasons"] == ["group_no_setup:direction_not_enabled"]
    assert active_plan.requested_scan_sides(BTC, ("long", "short")) == ("short",)


def test_saved_btc_long_selection_receives_only_its_own_alert(database, personal_btc_longs, monkeypatch):
    import test_user_journey_e2e as journey
    bot = journey.bot
    url, previous_signal = database
    now = datetime.now(timezone.utc)
    market = PublicMarket(monkeypatch, int(now.timestamp()))
    # The worker imports some trading modules by their legacy bare names.
    monkeypatch.setattr(bot.sc.snap, "build_group_snapshot", market.snapshot)
    monkeypatch.setattr(requests.sessions.Session, "request",
                        lambda *_args, **_kwargs: pytest.fail("Unexpected external HTTP request"))
    long_user, short_user, paused_user, legacy_user = 90401, 90402, 90403, 90404
    recipients = tuple(map(str, (long_user, short_user, paused_user, legacy_user)))
    monkeypatch.setattr(miniapp, "DATABASE_URL", url)
    monkeypatch.setattr(miniapp, "DEMO_MODE", False)
    monkeypatch.setattr(miniapp, "BOT_TOKEN", TOKEN)
    monkeypatch.setattr(miniapp, "rate_limiter", miniapp.SlidingWindowLimiter())
    with TestClient(miniapp.app) as client:
        save(client, long_user, {"long": [BTC], "short": []})
        save(client, short_user, {"long": [], "short": [BTC]})
        save(client, paused_user, {"long": [], "short": []})
    legacy, personal, demand = state.load_scanner_scopes(recipients)
    assert tuple(map(int, legacy)) == (legacy_user,)
    assert demand == {BTC: ("long", "short")}
    sent = []

    async def send(user, text, **_kwargs):
        sent.append((int(user), text))
        return True

    monkeypatch.setattr(bot.notifier, "send_message_to_user", send)
    monkeypatch.setattr(bot.st, "DATABASE_URL", url)
    monkeypatch.setattr(bot.st, "refresh_user_balance", lambda _: 0)
    monkeypatch.setattr(bot, "get_lang", lambda _: "ru")
    monkeypatch.setattr(bot, "MINI_APP_URL", "https://example.test")

    async def cycle():
        return await background_loops._scan_setup_batch(
            bot, asyncio.get_running_loop(), now, market.as_of, [BTC], personal, demand, 1,
        )

    summary, healthy = asyncio.run(cycle())
    assert healthy and summary["alerts_sent"] == summary["signals_persisted"] == 1, summary
    assert asyncio.run(cycle())[0]["alerts_sent"] == 0
    assert len(sent) == 1 and sent[0][0] == long_user and "BTC_USDT · LONG" in sent[0][1]
    with psycopg.connect(url) as conn:
        uid, signal_id, side, source = conn.execute(
            """SELECT a.telegram_user_id, s.id, s.side, s.source FROM user_signal_access a
               JOIN signals s ON s.id = a.signal_id""",
        ).fetchone()
        assert (uid, side, source) == (long_user, "LONG", PERSONAL_SCANNER_SOURCE)
        assert conn.execute("SELECT count(*) FROM user_signal_access").fetchone()[0] == 1
        assert conn.execute(miniapp.REQUESTED_SIGNAL_SQL, (short_user, signal_id)).fetchone() is None
        assert conn.execute(miniapp.REQUESTED_SIGNAL_SQL, (long_user, signal_id)).fetchone() is not None
        assert conn.execute("SELECT status FROM signal_lifecycle WHERE signal_id=%s",
                            (previous_signal,)).fetchone() == ("active",)
