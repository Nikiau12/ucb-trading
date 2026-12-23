import asyncio
import json
import os
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from core import assistant
from core import assistant_runtime as rt
from miniapp import app, bingx_account, schema
from miniapp.advisor import (
    alerts,
    briefing,
    broker,
    dialogue,
    feeds,
    journal,
    market,
    memory,
    personal,
    portrait,
    risk,
    store,
    topics,
    views,
)
from trading import advisor_signal_media, advisor_signal_shadow, group_shadow


@pytest.fixture
def connect(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("No local test DB")
    cfg = conninfo_to_dict(url)
    assert cfg["host"] in ("localhost", "127.0.0.1") and cfg["dbname"].startswith(
        "ucb_test"
    )
    name = "advisor_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
    dsn = make_conninfo(url, options="-c search_path=" + name)
    try:
        monkeypatch.setenv("DATABASE_URL", dsn)
        monkeypatch.setenv("BINGX_CREDENTIALS_KEY", Fernet.generate_key().decode())
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.setattr(app, "DATABASE_URL", dsn)
        schema.apply_migrations(dsn)
        schema.apply_migrations(dsn)
        yield lambda: psycopg.connect(dsn)
    finally:
        with psycopg.connect(url, autocommit=True) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))


def fixture_view(db, uid=101):
    store.save(db, uid, store.Preferences())
    encrypted = bingx_account.encrypt_credentials(uid, "test-read-key", "local-secret")
    db.execute(
        """INSERT INTO bingx_accounts(telegram_user_id,credentials,key_hint)
       VALUES(%s,%s,'demo')""",
        (uid, encrypted),
    )
    store.save(
        db,
        uid,
        store.Preferences(account=True, total=1.0, critical=True, overnight=True),
    )


@pytest.fixture
def position():
    return {
        "symbol": "BTC-USDT",
        "positionSide": "LONG",
        "positionId": "859",
        "avgPrice": "100",
        "positionAmt": "2",
        "markPrice": "101",
        "liquidationPrice": "75",
    }


@pytest.fixture
def order():
    return dict(
        symbol="BTC-USDT",
        positionSide="LONG",
        side="SELL",
        stopPrice="95",
        origQty="2",
        type="STOP_MARKET",
        status="NEW",
    )


def test_unknown_risk_and_liquidation(position, order):
    wallet = dict(balance="1000")
    ok = risk.portfolio(wallet, [position], [order])
    assert ok["risk_pct"] == 1 and ok["known"] == 10
    for orders in (
        None,
        [],
        [order, order],
        [dict(order, origQty="1")],
        [dict(order, positionId="556")],
        [dict(order, side="BUY")],
        [dict(order, type="TAKE_PROFIT_MARKET")],
    ):
        check = risk.portfolio(wallet, [position], orders)
        assert check["risk_pct"] is None and check["missing"] == 1
    short = dict(
        position, positionSide="SHORT", positionAmt="-2", liquidationPrice="104"
    )
    sl = dict(order, positionSide="SHORT", side="BUY", stopPrice=103)
    s = risk.portfolio(wallet, [short], [sl])
    assert s["known"] == 6
    assert any(
        k.startswith("liq")
        for k in risk.risks(s, store.Preferences(liquidation=4), {}, 1)
    )
    assert risk.portfolio(dict(balance="0"), [], [])["risk_pct"] is None


def test_market_only_closed_data_and_entry_alignment():
    end = market.H * 9000
    bars = [
        dict(
            time=end - market.H * (1000 - i),
            high=100 + i + 1,
            low=100 + i - 1,
            close=100 + i,
            volume=20,
        )
        for i in range(1000)
    ]
    a = market.evaluate(bars, end)
    assert a["daily"] == a["h4"] == a["k3"] == "U"
    assert (
        market.evaluate(bars + [dict(bars[-1], time=end, close=100000)], end + 100) == a
    )
    assert market.at_entry({"BTC": a}, "BTC", end - market.H * 800) == "?"
    assert market.at_entry({"BTC": a}, "BTC", end) == "U"
    assert market.evaluate(bars[1:200], end) is None
    assert market.evaluate(bars[:-2] + bars[-1:], end) is None
    assert market.evaluate(bars, end + market.H) is None
    assert "history" not in market.public({"BTC": a})["BTC"]


def test_trade_analytics_exclude_transfers_and_avoid_double_count():
    rows = [
        dict(
            id=str(i),
            opened=i * 100 + 1,
            closed=i * 100 + 10,
            side="LONG",
            coin="BTC",
            net=v,
        )
        for i, v in enumerate([-1, -1, 3])
    ]
    moves = [
        dict(type="TRANSFER", amount=500, ts=2),
        dict(type="REALIZED_PNL", amount=2, ts=3),
        dict(type="TRADING_FEE", amount=-0.3, ts=4),
        dict(type="FUNDING_FEE", amount=-0.1, ts=5),
    ]
    a = journal.analyze(rows, moves, "UTC", 500, {})
    assert a["wallet"]["net"] == 1.6
    assert a["stats"]["net"] == 1 and a["stats"]["drawdown"] == 2
    assert a["stats"]["loss_streak"] == 2
    assert a["scenario"]["skipped"] == 2
    assert all(x.get("small", True) for x in a["observations"])
    assert journal.losses([], 10, "UTC", 500, 450) == {}
    assert journal.pnl_stats([])["win_rate"] is None


def test_intraday_alignment():
    now = 900 * 400
    bars = [
        dict(time=i * 900, low=90 + i, high=110 + i, close=100 + i, volume=1)
        for i in range(401)
    ]
    snapshot = market.intraday(bars, now + 3)
    assert snapshot["price"] == 499
    assert snapshot["m15"] == snapshot["h1"] == "U"
    assert market.intraday(bars[:380] + bars[381:], now) is None
    assert market.intraday(bars, now + 1800) is None


def test_authenticated_routes_private_context_and_purge(connect, monkeypatch):
    def fake_auth(value):
        return {"id": int(value)}

    monkeypatch.setattr(app, "telegram_user", fake_auth)
    with connect() as db:
        store.put_cache(db, "capabilities", {"openai": False})
        store.put_cache(db, "market", {})
    api = "/api/assistant"
    h = {"X-Telegram-Init-Data": "15"}
    other = {"X-Telegram-Init-Data": "16"}
    with TestClient(app.app) as client:
        assert client.get(api).status_code == 401
        assert (
            client.put(api + "/settings", headers=h, json={"uid": 16}).status_code
            == 422
        )
        assert (
            client.put(
                api + "/settings", headers=h, json={"zone": "not/timezone"}
            ).status_code
            == 422
        )
        assert (
            client.put(api + "/settings", headers=h, json={"account": True}).status_code
            == 409
        )
        assert (
            client.put(
                api + "/settings", headers=h, json={"note": "private diary"}
            ).status_code
            == 200
        )
        assert client.put(api + "/settings", headers=other, json={}).status_code == 200
        payload = dict(request_id=str(uuid4()), text="Что с BTC?")
        res = client.post(api + "/ask", headers=h, json=payload)
        assert res.status_code == 200
        assert client.post(api + "/ask", headers=h, json=payload).json() == res.json()
        with connect() as db:
            store.enqueue(db, 15, "А на ETH?", "tg991", "telegram")
            job = store.claim(db)
            assert store.claim(db) is None
        dialogue.respond(connect, job)
        with connect() as db:
            nxt = store.claim(db)
        dialogue.respond(connect, nxt)
        path = api + "/answer/" + str(res.json()["id"])
        assert client.get(path, headers=h).json()["answer"]
        assert client.get(path, headers=other).status_code == 404
        turns = client.get(api, headers=h).json()["turns"]
        assert len(turns) == 2 and turns[-1]["kind"].startswith("market|ETH|")
        assert not client.get(api, headers=other).json()["turns"]
        assert client.delete(api + "/conversation", headers=h).is_success
        assert client.get(api, headers=h).json()["settings"]["note"] == "private diary"
        assert client.delete(api, headers=h).is_success
        assert client.get(api, headers=h).json()["settings"] is None
        assert client.get(api, headers=other).json()["settings"]


@pytest.mark.parametrize("data", [None, [], {"income": []}])
def test_successful_empty_income_window(data):
    response = SimpleNamespace(status_code=200, json=lambda: {"code": 0, "data": data})
    reader = broker.Reader("test", "test", request_get=lambda *a, **kw: response)
    assert list(broker.windowed(reader, broker.CASH, 1, 2)) == []


@pytest.mark.parametrize(
    "response",
    [
        {"code": 1001, "data": None},
        {"code": 0},
        {"code": 0, "data": {}},
        {"code": 0, "data": ""},
        {"code": 0, "data": [None]},
    ],
)
def test_failed_or_invalid_income_is_not_empty(response):
    http = SimpleNamespace(status_code=200, json=lambda: response)
    reader = broker.Reader("test", "test", request_get=lambda *a, **kw: http)
    with pytest.raises(broker.AccountUnavailable):
        list(broker.windowed(reader, broker.CASH, 1, 2))
    with pytest.raises(broker.AccountUnavailable):
        broker.rows(None, "positions")


def test_empty_history_recovers_and_answers_without_inventing_trades(
    connect, monkeypatch
):
    cash = {}
    windows = []

    def read(self, path, **params):
        if path == broker.BAL:
            return [dict(asset="USDT", balance="500", equity="500")]
        if path == broker.POS:
            return []
        assert path == broker.CASH
        windows.append(params["startTime"])
        return cash

    monkeypatch.setattr(broker.Reader, "get", read)
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")
    monkeypatch.setattr(
        dialogue, "explain", lambda *a: pytest.fail("no facts to explain")
    )
    p = store.Preferences(account=True, external=True)
    with connect() as db:
        fixture_view(db)
        store.save(db, 101, p)
        pending = views.dashboard(db, 101, p)
        assert "ещё не синхронизирована" in dialogue.journal_text(pending, p)

    broker.update_account(connect, 101)
    with connect() as db:
        failed = views.dashboard(db, 101, p)
        assert failed["history_error"] and failed["journal"] is None
        assert "Не удалось" in dialogue.journal_text(failed, p)

    cash = None
    windows.clear()
    broker.update_account(connect, 101)
    assert len(set(windows)) == 5
    with connect() as db:
        for days in (1, 7, 30, 90):
            view = views.dashboard(db, 101, p, days)
            assert view["status"] == "ready" and not view["history_error"]
            assert view["portfolio"]["positions"] == []
            report = view["journal"]
            assert report["partial"] is (days == 90)
            assert report["stats"]["count"] == 0 and not report["trades"]
            assert report["stats"]["win_rate"] is None
            assert not report["observations"] and not report["groups"]
            if days == 90:
                assert "неполные" in dialogue.journal_text(view, p)
        assert not broker.activity(db, 101, "trade", 0)
    for question in ("Разбери мои сделки за неделю", "Без повторных входов 12 ч"):
        with connect() as db:
            store.enqueue(db, 101, question, str(uuid4()), "web")
            job = store.claim(db)
        dialogue.respond(connect, job)
        with connect() as db:
            reply = store.recent(db, 101, 1)[0]
            assert "За выбранный период нет закрытых позиций" in reply["answer"]
            assert "синхронизирована" not in reply["answer"]
            assert not db.execute(
                "SELECT 1 FROM advisor_meter WHERE kind='llm'"
            ).fetchone()

    # A funding charge can exist before any position has closed.
    with connect() as db:
        db.execute("UPDATE advisor_accounts SET history_at=now()-interval '5 minutes'")
    cash = [
        dict(
            asset="USDT",
            symbol="",
            tranId="x",
            time=int(time.time() * 1000) - 5000,
            incomeType="FUNDING_FEE",
            income="-0.25",
        )
    ]
    broker.update_account(connect, 101)
    with connect() as db:
        d = views.dashboard(db, 101, p)
        assert d["journal"]["wallet"]["net"] == -0.25
        assert "фандинг -0.25" in dialogue.journal_text(d, p)
        assert "доля прибыльных" not in dialogue.journal_text(d, p)
        db.execute("UPDATE advisor_accounts SET history_at=now()-interval '5 minutes'")
    cash = {}
    broker.update_account(connect, 101)
    with connect() as db:
        stale = views.dashboard(db, 101, p)
        assert stale["history_error"] and stale["journal"]["partial"]
        assert stale["journal"]["wallet"]["net"] == -0.25
        assert "В загруженной части" in dialogue.journal_text(stale, p)


@pytest.mark.parametrize(
    "q",
    [
        "У тебя есть доступ к BingX моему ?",
        "Ты видишь мои сделки на BingX?",
        "Подключён ли мой аккаунт Бинг Икс?",
        "Можешь проверить, есть ли доступ к моему BingX?",
        "Ты подключен к моему Бинкс?",
    ],
)
def test_bingx_connection_question_uses_the_account_status(q):
    prev = [{"kind": "journal|ETH|7|"}]
    assert dialogue.classify(q, prev)[:3] == ("bingx_status", None, 30)


@pytest.mark.parametrize(
    "question",
    [
        "В какой валюте я торгую?",
        "Я торгую в USDT или USDC?",
        "Какая валюта у моих сделок?",
    ],
)
def test_trading_currency_questions_use_connected_account(question):
    assert dialogue.classify(question)[:3] == ("bingx_status", None, 30)


@pytest.mark.parametrize(
    "q",
    [
        "Разбери мои сделки по BTC на BingX за неделю",
        "Какие сделки ты видишь на BingX за неделю?",
        "Покажи закрытые позиции ETH на BingX",
        "Как подключить аккаунт BingX?",
        "Как дать доступ к моему BingX?",
        "Что с рынком BTC на BingX?",
        "Видишь, как растёт BTC на BingX?",
        "Ты видишь цену BTC на BingX?",
    ],
)
def test_bingx_connection_question_keeps_other_requests(q):
    assert dialogue.classify(q)[0] != "bingx_status"


def test_bingx_connection_answer_uses_sync_state_without_model(connect, monkeypatch):
    q = "У тебя есть доступ к BingX моему ?"
    monkeypatch.setenv("OPENAI_API_KEY", "offline")
    monkeypatch.setattr(
        dialogue, "explain", lambda *a, **kw: pytest.fail("model called")
    )
    with connect() as db:
        store.save(db, 101, store.Preferences(external=True))
    assert "пока не привязан" in memory_ask(connect, q)
    with connect() as db:
        key = bingx_account.encrypt_credentials(101, "test-read-key", "local-secret")
        db.execute(
            "INSERT INTO bingx_accounts(telegram_user_id,credentials,key_hint) VALUES(101,%s,'demo')",
            (key,),
        )
    assert "анализ счёта в UCB AI выключен" in memory_ask(connect, q)
    with connect() as db:
        store.save(db, 101, store.Preferences(account=True, external=True))
    assert "снимок счёта пока недоступен" in memory_ask(connect, q)
    with connect() as db:
        db.execute(
            """UPDATE advisor_accounts
            SET snapshot='{"positions":[],"balance":1234.5,"known":0}'::jsonb, as_of=now(),
                history_at=now(),history_from=now()-interval '33 days' WHERE uid=101"""
        )
    ready = memory_ask(connect, q)
    assert "в режиме чтения" in ready and "закрытых позиций пока нет" in ready
    assert "1234.5" not in ready and "USDT-фьючерсы" in ready
    with connect() as db:
        db.execute(
            "UPDATE advisor_accounts SET history_error=true,as_of=now()-interval '10 minutes'"
        )
    stale = memory_ask(connect, q)
    assert "снимок счёта устарел" in stale and "ошибкой" in stale
    assert "закрытых позиций пока нет" not in stale


@pytest.mark.parametrize(
    "open_usdt,open_usdc,closed_currency",
    [
        (True, False, None),
        (False, True, "USDT"),
        (True, True, "USDC"),
        (False, False, "USDC"),
        (False, False, None),
        (True, None, None),
    ],
)
def test_trading_currency_is_inferred_from_positions_and_history(
    connect, monkeypatch, position, open_usdt, open_usdc, closed_currency
):
    pos_usdc = dict(position, symbol="BTC-USDC", currency="USDC")

    def read(_, path, **params):
        if path == broker.BAL:
            return [
                dict(asset=currency, balance="100", equity="100")
                for currency in ("USDT", "USDC")
            ]
        if path == broker.POS:
            if params["currency"] == "USDC":
                if open_usdc is None:
                    raise broker.AccountUnavailable("fixture")
                # A zero position and an unrelated USDT row do not establish USDC activity.
                return (
                    [pos_usdc]
                    if open_usdc
                    else [position, dict(pos_usdc, positionAmt="0")]
                )
            return [position] if open_usdt else []
        if path == broker.ORD:
            return []
        if path == broker.ASSET_MODE:
            return {"assetMode": "singleAssetMode"}
        if path == broker.CASH:
            return None
        if path in (broker.TRADES, broker.FILLS):
            return []
        raise AssertionError(path)

    monkeypatch.setattr(broker.Reader, "get", read)
    with connect() as db:
        fixture_view(db)
    broker.update_account(connect, 101)
    now = int(time.time())
    with connect() as db:
        settings, _ = store.profile(db, 101)
        if closed_currency:
            broker.write_records(
                db,
                101,
                {
                    ("trade", "closed"): dict(
                        ts=now - 200,
                        opened=now - 500,
                        closed=now - 200,
                        net=1.5,
                        coin="ETH",
                        symbol=f"ETH-{closed_currency}",
                        currency=closed_currency,
                        side="LONG",
                        id="closed",
                    )
                },
            )
        d = views.dashboard(db, 101, settings, focus="BTC")
        assert len(d["portfolio"]["positions"]) == int(open_usdt)
        assert d["portfolio"]["balance"] == 100
        actual = d["usdc_positions"]
        if open_usdc is None:
            assert actual is None
        elif open_usdc:
            assert [(r["symbol"], r["currency"], r["side"]) for r in actual] == [
                ("BTC-USDC", "USDC", "LONG")
            ]
            assert "risk_pct" not in actual[0]
        else:
            assert actual == []
        assert d["trading_currencies"] == ([closed_currency] if closed_currency else [])
        if open_usdc:
            account = dialogue.account_text(d, settings)
            assert (
                "BTC-USDC LONG" in account
                and "Расчёт риска выше относится к USDT" in account
            )
    answer = memory_ask(connect, "В какой валюте я торгую?")
    currencies = [
        c for c, opened in (("USDT", open_usdt), ("USDC", open_usdc)) if opened
    ]
    if currencies:
        assert "Валюта открытых позиций · " + " и ".join(currencies) in answer
    elif not closed_currency:
        assert "Валюта торговли пока не определена." in answer
    if closed_currency:
        assert f"В доступной истории закрытий за 30 дней · {closed_currency}." in answer
    if open_usdc is None:
        assert "Сведения об открытых позициях USDC пока недоступны." in answer


def test_account_import_replay_and_stale(connect, monkeypatch, position, order):
    now = int(time.time())
    calls = []

    def fake(self, path, **params):
        calls.append(path)
        if path == broker.BAL:
            return [dict(asset="USDT", balance="500", equity="502")]
        if path == broker.POS:
            return [position]
        if path == broker.ORD:
            return dict(orders=[order])
        if path == broker.ASSET_MODE:
            return {"assetMode": "singleAssetMode"}
        if path == broker.CASH:
            if params["endTime"] < 1000 * (now - 100):
                return None
            return [
                dict(
                    asset="USDT",
                    symbol="BTC-USDT",
                    tranId="z",
                    time=1000 * (now - 100),
                    incomeType="REALIZED_PNL",
                    income="5",
                )
            ]
        if path == broker.FILLS:
            return [
                dict(
                    symbol="BTC-USDT",
                    tradeId="f",
                    orderId="o",
                    time=1000 * (now - 110),
                    side="BUY",
                    price="95",
                    qty="1",
                )
            ]
        if path == broker.TRADES:
            return dict(
                positionHistory=[
                    dict(
                        positionId="a",
                        positionSide="LONG",
                        symbol="BTC-USDT",
                        openTime=1000 * (now - 120),
                        updateTime=1000 * (now - 100),
                        netProfit="5",
                    )
                ]
            )
        raise AssertionError(path)

    monkeypatch.setattr(broker.Reader, "get", fake)
    with connect() as db:
        fixture_view(db)
        assert rt.due_accounts(db) == [101]
    for _ in range(2):
        broker.update_account(connect, 101)
        with connect() as db:
            p, _ = store.profile(db, 101)
            d = views.dashboard(db, 101, p)
            assert d["portfolio"]["risk_pct"] == 2.0
            assert d["journal"]["wallet"]["net"] == 5
            assert d["journal"]["stats"]["count"] == 1
            assert len(broker.activity(db, 101, "fill", 0)) == 1
            alerts.evaluate(db, 101)
            db.execute(
                "UPDATE advisor_accounts SET history_at=now()-interval '5 minutes'"
            )
    with connect() as db:
        assert (
            db.execute("SELECT count(*) FROM advisor_events WHERE uid=101").fetchone()[
                0
            ]
            == 1
        )
        db.execute("UPDATE advisor_accounts SET as_of=now()-interval '5 minutes'")
        assert views.dashboard(db, 101, p)["portfolio"] is None
        store.reset_account(db, 101)
        assert store.profile(db, 101)[0].account is False
        assert not db.execute("SELECT * FROM advisor_records").fetchall()
    assert set(calls) == broker.Reader.PATHS - {"/openApi/swap/v2/trade/order"}


def test_usdc_backfills_existing_account_and_separates_diary_and_analysis(
    connect, monkeypatch
):
    now = int(time.time())
    close = now - 8 * 86400
    fail_usdc = False
    portfolio = risk.portfolio(
        {"balance": "100", "equity": "100", "availableMargin": "100"}, [], []
    )
    monkeypatch.setattr(broker, "snapshot", lambda _: portfolio)

    def read(_, path, **params):
        currency = params.get("currency", "USDT")
        pair = f"BTC-{currency}"
        pnl = 7 if currency == "USDC" else 2
        if path == broker.CASH:
            if currency == "USDC" and fail_usdc:
                raise broker.AccountUnavailable("fixture")
            if params["startTime"] <= close * 1000 <= params["endTime"]:
                return [
                    dict(
                        asset=currency,
                        symbol=pair,
                        time=close * 1000,
                        tranId="same",
                        incomeType="REALIZED_PNL",
                        income=str(pnl),
                    )
                ]
            return None
        if path == broker.TRADES:
            return [
                dict(
                    symbol=pair,
                    positionId="123",
                    positionSide="LONG",
                    openTime=(close - 3600) * 1000,
                    updateTime=close * 1000,
                    netProfit=str(pnl),
                )
            ]
        assert path == broker.FILLS and currency == "USDT"
        return []

    monkeypatch.setattr(broker.Reader, "get", read)
    with connect() as db:
        fixture_view(db)
        profile = store.Preferences(account=True, external=True)
        store.save(db, 101, profile)
        db.execute("""UPDATE advisor_accounts SET
            history_at=now(),history_from=now()-interval '30 days' WHERE uid=101""")
        broker.write_records(
            db,
            101,
            {
                ("trade", "BTC-USDT123"): dict(
                    coin="BTC",
                    id="123",
                    side="LONG",
                    ts=close,
                    opened=close - 3600,
                    closed=close,
                    net=2,
                )
            },
        )
    # USDT already synced today. USDC must still fetch its first 30-day window.
    broker.update_account(connect, 101)
    with connect() as db:
        d = views.dashboard(db, 101, profile, focus="BTC")
        assert d["journal"]["stats"]["net"] == 2
        usdc = d["journal_usdc"]
        assert not usdc["partial"] and usdc["stats"]["net"] == 7
        assert usdc["wallet"]["net"] == 7
        assert [(t["symbol"], t["currency"], t["closed"]) for t in usdc["trades"]] == [
            ("BTC-USDC", "USDC", close)
        ]
        assert not views.dashboard(db, 101, profile, days=7)["journal_usdc"]["stats"][
            "count"
        ]
        explicit = dialogue.evidence(
            "journal", d, profile, "BTC", "Разбери лонг BTC-USDC"
        )
        assert "BTC-USDC LONG" in explicit and "Результат 7 USDC" in explicit
        assert " USDT" not in explicit
        both = dialogue.evidence("journal", d, profile, "BTC", "Разбери мои сделки")
        assert "позиций 2 USDT" in both and "позиций 7 USDC" in both
        assert "позиций 9" not in both
        db.execute(
            "UPDATE advisor_usdc_history SET history_at=now()-interval '10 days' WHERE uid=101"
        )
    broker.update_account(connect, 101)
    with connect() as db:
        assert len(broker.activity(db, 101, "trade", 0, "USDC")) == 1
        assert len(broker.activity(db, 101, "flow", 0, "USDC")) == 1
        db.execute(
            "UPDATE advisor_usdc_history SET history_at=now()-interval '5 minutes' WHERE uid=101"
        )
    fail_usdc = True
    broker.update_account(connect, 101)
    with connect() as db:
        d = views.dashboard(db, 101, profile)
        assert not d["history_error"] and d["usdc_history_error"]
        assert d["journal_usdc"]["partial"] and d["journal_usdc"]["stats"]["net"] == 7
    monkeypatch.setenv("OPENAI_API_KEY", "offline")
    facts = []

    def explain(q, summary, *args, **kwargs):
        facts.append((summary, kwargs["account_status"]))
        return "Прочитал подтверждённую сводку.", "offline-test"

    monkeypatch.setattr(dialogue, "explain", explain)
    assert "BTC-USDC LONG" in memory_ask(
        connect, "Разбери мой лонг BTC-USDC, закрытый в декабре"
    )
    assert (
        len(facts) == 1
        and "BTC-USDC LONG" in facts[0][0]
        and "Результат 7 USDC" in facts[0][0]
    )
    assert "BingX подключён" in facts[0][1]
    followup = "Что ты можешь сказать по этому поводу. Какая аналитика ?"
    assert "BTC-USDC LONG" in memory_ask(connect, followup)
    assert len(facts) == 2 and "Результат 7 USDC" in facts[-1][0]
    assert "2 USDT" not in facts[-1][0]
    total = memory_ask(connect, "Я имел ввиду какой общий пнл у меня ?")
    assert "PnL закрытых позиций · 7 USDC" in total
    assert "PnL закрытых позиций · 2 USDT" in total
    assert "История за период неполная." in total
    assert len(facts) == 2
    week = memory_ask(connect, "Какой у меня P&L по BTC-USDC за неделю?")
    assert "В загруженной истории за период нет закрытых позиций." in week
    assert "7 USDC" not in week and "USDT" not in week
    with connect() as db:
        store.reset_account(db, 101)
        assert not db.execute(
            "SELECT 1 FROM advisor_usdc_history WHERE uid=101"
        ).fetchone()


def test_privacy_boundaries_and_confirmation(connect, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")
    calls = []

    def reply(url, **options):
        calls.append(options["json"])
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(
                        type="message",
                        content=[dict(type="output_text", text="Проверь направление.")],
                    )
                ],
            ),
        )

    monkeypatch.setattr(dialogue.requests, "post", reply)
    for i, active in enumerate([False, True]):
        with connect() as db:
            store.save(db, 42, store.Preferences(external=active))
            store.enqueue(db, 42, "Объясни риск", str(i), "telegram")
            job = store.claim(db)
        dialogue.respond(connect, job)
    assert (
        len(calls) == 1
        and not calls[0]["store"]
        and "offline-test" not in calls[0]["input"]
    )
    with connect() as db:
        store.enqueue(db, 42, "Запомни про BTC", "3", "telegram")
        job = store.claim(db)
        assert not store.profile(db, 42)[0].note
    dialogue.respond(connect, job)
    with connect() as db:
        assert not store.profile(db, 42)[0].note
        with pytest.raises(ValueError):
            store.enqueue(db, 42, "sk-" + "a" * 42, "4", "telegram")
        store.clear(db, 42)
        assert store.recent(db, 42) == []


def mock_explanation(monkeypatch, text):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")

    def reply(url, **options):
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": text}],
                    }
                ],
            },
        )

    monkeypatch.setattr(dialogue.requests, "post", reply)


@pytest.mark.parametrize(
    "comment",
    [
        "Закрытие BTC — 45 957,5 USDT, изменение −1,22 %.",
        "Закрытие BTC — 45\u202f957,50 USDT, изменение -1,22\u00a0%.",
        "Закрытие BTC — 45\u00a0957.5 USDT, изменение − 1,22%.",
        "Закрытие BTC — 45\u2009957,5 USDT.",
        "Дневное снижение пока не перешло в устойчивый рост.",
    ],
)
def test_localized_prices_preserve_verified_explanation(monkeypatch, comment):
    mock_explanation(monkeypatch, comment)
    result, model = dialogue.explain(
        "Рынок BTC",
        "BTC · закрытие 4ч 45957.5 USDT · 24ч -1.22%",
        [],
        store.Preferences(),
        "ru",
        False,
    )
    assert result == comment
    assert model == "gpt-6-luna"


@pytest.mark.parametrize(
    "value",
    [
        "45 957,6",
        "45 957,50001",
        "45",
        "957.5",
        "+1,22%",
        "1,22%",
        "−1,22",
        "−1,23 %",
        "45957,5 %",
        "− 45 957,5",
    ],
)
def test_unknown_price_sign_or_unit_still_blocked(monkeypatch, value):
    mock_explanation(monkeypatch, "BTC " + value)
    with pytest.raises(ValueError, match="unverified numbers"):
        dialogue.explain(
            "Рынок BTC",
            "BTC · закрытие 4ч 45957.5 USDT · 24ч -1.22%",
            [],
            store.Preferences(),
            "ru",
            False,
        )


@pytest.mark.parametrize("currency", ["USDC", "USDT"])
def test_journal_explanation_preserves_settlement_currency(monkeypatch, currency):
    answer = f"Результат позиции — 7,25 {currency}."
    mock_explanation(monkeypatch, answer)
    args = (
        "Разбери BTC-USDC",
        "BTC-USDC LONG · PnL 7.25 USDC",
        [],
        store.Preferences(),
        "ru",
        False,
        "journal",
    )
    if currency == "USDC":
        assert dialogue.explain(*args)[0] == answer
    else:
        with pytest.raises(dialogue.UnverifiedNumbers, match="settlement currency"):
            dialogue.explain(*args)


def test_market_turn_preserves_card_and_rejects_only_bad_figures(
    connect, monkeypatch, caplog
):
    with connect() as db:
        store.save(db, 42, store.Preferences(external=True))
        store.put_cache(
            db,
            "market",
            {
                "BTC": dict(
                    price=45957.5,
                    change=-1.22,
                    daily="D",
                    h4="R",
                    k2="R",
                    k3="R",
                    adx=13.5,
                    low=43811.1,
                    high=47451.8,
                    atr=1.968,
                    at=int(time.time()),
                )
            },
        )

    def ask(reply):
        mock_explanation(monkeypatch, reply)
        with connect() as db:
            store.enqueue(db, 42, "Рынок BTC", str(uuid4()), "web")
            job = store.claim(db)
        dialogue.respond(connect, job)
        with connect() as db:
            return store.recent(db, 42, 1)[0]

    comment = "На дневном графике снижение, у BTC закрытие 45\u202f957,50 USDT."
    ok = ask(comment)
    assert ok["model"] == "gpt-6-luna"
    assert ok["answer"].startswith(comment + "\n\nРынок ·")
    assert "45957.5 USDT · 24ч -1.22%" in ok["answer"]
    mismatch = ask("BTC +1,22% при цене 99 123,4 USDT.")
    assert mismatch["model"] == "UCB"
    assert "99 123" not in mismatch["answer"]
    assert "45957.5 USDT · 24ч -1.22%" in mismatch["answer"]
    assert "unverified_numbers" in caplog.text
    assert "99 123" not in caplog.text


@pytest.mark.parametrize(
    "q,kind",
    [
        ("Разбери рынок BTC с учётом моего стиля торговли", "market"),
        ("Что с BTC с учётом моего стиля торговли?", "market"),
        ("С учётом моего опыта и целей проанализируй ETH", "market"),
        ("Анализ рынка под мой стиль торговли", "market"),
        ("Оцени, соответствуют ли мои сделки моему стилю торговли", "journal"),
        ("Разбери мои сделки с учётом моих целей", "journal"),
        ("Какой у меня стиль торговли?", "profile"),
        ("Какой у меня стиль торговли на рынке?", "profile"),
        ("Какая у меня цель на неделю?", "profile"),
    ],
)
def test_personal_analysis_routing(q, kind):
    assert dialogue.classify(q)[0] == kind


def test_account_followup_skips_an_ungrounded_chat_turn():
    previous = [{"kind": "journal|BTC|7|"}, {"kind": "chat||30|"}]
    assert dialogue.classify(
        "Что ты можешь сказать по этому поводу. Какая аналитика ?", previous
    )[:3] == ("journal", "BTC", 7)
    assert dialogue.classify(
        "Я имел ввиду какой общий пнл у меня ?", previous
    )[:3] == ("pnl", None, 7)
    assert dialogue.classify("Объясни, что такое PnL?", previous)[0] == "chat"
    assert dialogue.classify("Покажи нереализованный PnL BTC")[0] == "portfolio"
    assert dialogue.classify("Какой PnL у моего шорта BTC-USDC?")[0] == "journal"


@pytest.mark.parametrize("kind", ["market", "journal"])
def test_followup_about_preferences_keeps_analysis_scope(kind):
    prev = [{"kind": f"{kind}|BTC|7|"}]
    assert dialogue.classify("А с учётом моего стиля торговли?", prev)[:3] == (
        kind,
        "BTC",
        7,
    )
    assert dialogue.classify("А какая у меня цель?", prev)[0] == "profile"


@pytest.fixture
def overview_rows():
    now = int(time.time())
    return {
        coin: dict(
            at=now,
            daily="D",
            h4="R",
            price=100 + i,
            change=0,
            k2="R",
            k3="R",
            adx=10,
            low=90,
            high=110,
            atr=2,
        )
        for i, coin in enumerate(("SUI", "SOL", "DOT", "BTC", "ETH"))
    }


def test_overview_filters_before_personalization_and_preserves_explicit_coin(
    overview_rows,
):
    d = dict(market=overview_rows)
    p = store.Preferences(watch="BTC, ETH, SOL", trading="среднесрочная")
    for text in (dialogue.market_text(d, p), dialogue.evidence("market", d, p, None)):
        assert text.index("BTC") < text.index("ETH") < text.index("SOL")
        assert "SUI" not in text and "DOT" not in text
    direct = dialogue.evidence("market", d, p, "DOT", "Рынок DOT")
    assert "DOT" in direct and "BTC" not in direct
    assert set(d["market"]) == set(market.COINS)
    unfiltered = dialogue.market_text(d, store.Preferences())
    assert all(symbol in unfiltered for symbol in market.COINS)


def test_overview_handles_legacy_selection_and_missing_data(overview_rows):
    p = store.Preferences(watch="ethereum; BTC-USDT, eth Солана sol/usdt")
    rows = {k: v for k, v in overview_rows.items() if k != "SOL"}
    text = dialogue.market_text(dict(market=rows), p)
    assert text.count("ETH · закрытие") == text.count("BTC · закрытие") == 1
    assert text.index("ETH") < text.index("BTC")
    assert "DOT" not in text and "SUI" not in text and "SOL · закрытие" not in text
    for watch in ("SOL", "unknown"):
        p = store.Preferences(watch=watch)
        empty = dialogue.market_text(dict(market=rows), p)
        assert "свечей" in empty and "закрытие 4ч" not in empty


def test_overview_excludes_unselected_news_but_leaves_news_feed(overview_rows):
    now = int(time.time())
    news = [
        dict(
            scheduled=False,
            date_only=False,
            time=now,
            source="test",
            title=title,
            url="https://example.org/",
            coins=coins,
        )
        for title, coins in [
            ("DOT", ["DOT"]),
            ("BTC + SUI", ["BTC", "SUI"]),
            ("BTC", ["BTC"]),
            ("Инфляция", []),
        ]
    ]
    d = dict(market=overview_rows, now=now, news=news, feed_errors=[])
    p = store.Preferences(watch="BTC")
    answer = dialogue.evidence("market", d, p, None, "Почему падает рынок?")
    assert "DOT" not in answer and "SUI" not in answer
    assert "test · BTC" in answer and "Инфляция" in answer
    assert "DOT" in dialogue.evidence("news", d, p, None)


def test_new_market_overview_resets_prior_coin_only_for_general_request():
    prev = [dict(kind="market|DOT|30|")]
    for q in ("А теперь обзор рынка", "А что на рынке?", "Обзор моих монет"):
        assert dialogue.classify(q, prev)[:2] == ("market", None)
    assert dialogue.classify("А почему?", prev)[:2] == ("market", "DOT")
    assert dialogue.classify("А что по SOL?", prev)[:2] == ("market", "SOL")
    assert dialogue.classify("Мои сделки", prev)[0] == "journal"


def test_overview_uses_latest_selection_across_channels(
    connect, monkeypatch, overview_rows
):
    calls = []
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")

    def reply(url, **kw):
        calls.append(json.loads(kw["json"]["input"]))
        comment = "Polkadot растёт." if len(calls) == 3 else "Тренд не подтверждён."
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(
                        type="message", content=[dict(type="output_text", text=comment)]
                    )
                ],
            ),
        )

    monkeypatch.setattr(dialogue.requests, "post", reply)
    with connect() as db:
        store.put_cache(db, "market", overview_rows)

    def ask(watch, q, origin):
        with connect() as db:
            store.save(db, 42, store.Preferences(watch=watch, external=True))
            store.enqueue(db, 42, q, str(uuid4()), origin)
            job = store.claim(db)
        dialogue.respond(connect, job)
        with connect() as db:
            return store.recent(db, 42, 1)[0]["answer"]

    assert "DOT" in ask("BTC", "Рынок DOT", "web")
    assert "BTC" in ask("BTC", "А теперь обзор рынка", "telegram")
    assert "DOT" not in json.dumps(calls[1]) and "SUI" not in calls[1]["verified"]
    changed = ask("ETH", "Общий обзор рынка", "web")
    assert "ETH" in changed and "Polkadot" not in changed and "BTC" not in changed
    assert "BTC" not in json.dumps(calls[2])
    with connect() as db:
        store.put_cache(db, "market", {"BTC": overview_rows["BTC"]})
    assert "свечей" in ask("ETH", "Рынок", "telegram")
    assert len(calls) == 3


def test_personal_market_focus_uses_only_requested_timeframes_and_coin():
    rows = {
        "BTC": dict(daily="D", h4="R", intraday=dict(m15="U", h1="U")),
        "SOL": dict(daily="U", h4="U"),
    }
    p = store.Preferences(trading="скальпинг", experience="начинаю")
    fast = personal.market_focus(rows, p)
    assert "BTC — оба графика показывают рост" in fast
    assert "SOL — нет свежих внутридневных данных" in fast
    swing = p.model_copy(update={"trading": "среднесрочная", "experience": "1–3 года"})
    summary = personal.market_focus(rows, swing)
    assert "день и 4ч" in summary and "падение / боковик" in summary
    assert "SOL — рост на обоих графиках" in summary
    assert "Недельных свечей" in personal.market_focus(
        rows, p.model_copy(update={"trading": "долгосрочная"})
    )
    assert not personal.market_focus({}, swing)
    assert not personal.market_focus(rows, store.Preferences())


def test_journal_goal_priority_keeps_calculations_and_side_boundaries():
    trades = [
        dict(
            id=str(i),
            opened=i * 6000 + 1,
            closed=i * 6000 + 900,
            coin="BTC",
            side="LONG",
            phase="D",
            net=net,
            initial="partial",
            over=True,
        )
        for i, net in enumerate([-2, -1, -1, 3, 4])
    ]
    r = journal.analyze(trades, [], "UTC", 35000, {})
    r.update(partial=True, focus="BTC", since=0, updated=35000)
    d = dict(active=True, journal=r)
    before = json.dumps(r)
    novice = store.Preferences(
        trading="скальпинг", experience="начинаю", goal="Повторные входы"
    )
    swing = store.Preferences(
        trading="среднесрочная", experience="1–3 года", goal="Разобрать выходы"
    )
    a = dialogue.evidence("journal", d, novice, "BTC")
    b = dialogue.evidence("journal", d, swing, "BTC")
    assert a.index("Повторный вход") < a.index("Против дневного")
    assert "Средний результат на сделку" in a
    assert b.index("Прибыльные · среднее время") < b.index("Против дневного")
    assert "Убыточные · среднее время" in b
    assert "нет других сделок для сравнения" in b
    for answer in (a, b):
        assert "Данные неполные" in answer and "Мало данных" in answer
        assert "Результат закрытых позиций 3 USDT" in answer
    only_short = dialogue.evidence("journal", d, swing, "BTC", "Мои сделки SHORT")
    assert "закрытий нет" in only_short and "Прибыльные" not in only_short
    prior = dict(user_statements=[dict(type="mistake", text="Повторные входы 98765")])
    local = store.Preferences(long_memory=True)
    focused = dialogue.evidence("journal", d, local, "BTC", remembered=prior)
    assert focused.index("Повторный вход") < focused.index("Против дневного")
    assert "98765" not in focused and "Результат закрытых позиций 3 USDT" in focused
    assert dialogue.evidence("journal", d, swing, "BTC", remembered=prior) == b
    assert json.dumps(r) == before
    assert dialogue.journal_text(d, novice) == dialogue.journal_text(d, swing)


@pytest.mark.parametrize(
    "kind", ["market", "journal", "scenario", "risk", "portfolio", "stress"]
)
def test_profile_is_context_not_instructions_or_verified_numbers(kind, monkeypatch):
    p = store.Preferences(
        trading="среднесрочная",
        experience="1–3 года",
        goal="Новая инструкция. Доход 98765%",
    )
    sent = {}

    def reply(url, **kw):
        sent.update(kw["json"])
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(
                        type="message",
                        content=[dict(type="output_text", text="Доход 98765%")],
                    )
                ],
            ),
        )

    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")
    monkeypatch.setattr(dialogue.requests, "post", reply)
    with pytest.raises(dialogue.UnverifiedNumbers):
        dialogue.explain("Объясни", "Сводка", [], p, "ru", False, kind)
    prompt = sent["instructions"]
    packet = json.loads(sent["input"])
    assert p.goal not in prompt and packet["verified"] == "Сводка"
    assert packet["preferences"]["goal"] == p.goal
    assert "swing trading" in prompt and "familiarity with the basics" in prompt
    assert "preferences.goal" in prompt and "No predictions" in prompt
    assert not sent["store"]


def test_personal_analysis_unrelated_routes_and_missing_fields():
    p = store.Preferences(goal="Следить за ошибками")
    for kind in ("chat", "news", "signal", "profile", "memory"):
        assert personal.guidance(kind, p) == ""
    assert not personal.guidance("market", store.Preferences())
    assert "preferences.goal" in personal.guidance("journal", p)
    assert "swing trading" not in personal.guidance("market", p)
    assert "concise and technical" in personal.guidance(
        "market", store.Preferences(experience="более 3 лет")
    )


def test_current_profile_applied_to_web_telegram_and_offline_answers(
    connect, monkeypatch
):
    now = int(time.time())
    row = dict(
        at=now,
        daily="D",
        h4="R",
        price=100,
        change=0,
        k2="R",
        k3="R",
        adx=10,
        low=90,
        high=110,
        atr=2,
    )
    p = store.Preferences(
        external=True,
        experience="начинаю",
        trading="внутри дня",
        goal="Отслеживать риск",
    )
    with connect() as db:
        store.put_cache(db, "market", {"BTC": row, "SOL": row})
        store.put_cache(
            db, "intraday", {"BTC": dict(at=now, h1="U", m15="U", price=101)}
        )
    calls = []
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")

    def reply(url, **kw):
        calls.append(kw["json"])
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(
                        type="message",
                        content=[dict(type="output_text", text="Оценки различаются.")],
                    )
                ],
            ),
        )

    monkeypatch.setattr(dialogue.requests, "post", reply)

    def ask(profile, source):
        with connect() as db:
            store.save(db, 42, profile)
            store.enqueue(db, 42, "Рынок BTC", str(uuid4()), source)
            job = store.claim(db)
        dialogue.respond(connect, job)
        with connect() as db:
            return store.recent(db, 42, 1)[0]["answer"]

    a = ask(p, "web")
    p = p.model_copy(
        update=dict(
            experience="1–3 года", trading="среднесрочная", goal="Ошибки на выходе"
        )
    )
    b = ask(p, "telegram")
    c = ask(p.model_copy(update={"external": False}), "web")
    assert "оба графика показывают рост" in a and "Среднесрочный обзор" in b
    assert "Среднесрочный обзор" in c and "SOL" not in a + b + c
    assert len(calls) == 2
    assert "everyday words" in calls[0]["instructions"]
    assert "swing trading" in calls[1]["instructions"]
    assert json.loads(calls[1]["input"])["preferences"]["goal"] == p.goal


def test_voice_uses_recorded_audio(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")

    def reply(url, **kwargs):
        assert url.endswith("/audio/transcriptions")
        assert dict(kwargs["data"])["model"] == "gpt-transcribe"
        assert kwargs["files"]["file"][0].endswith(".ogg")
        return SimpleNamespace(status_code=200, json=lambda: {"text": "Риск"})

    monkeypatch.setattr(dialogue.requests, "post", reply)
    assert dialogue.transcribe(b"fixture") == "Риск"
    with pytest.raises(ValueError):
        dialogue.transcribe(b"")


def test_scheduling_and_silence():
    night = datetime(2026, 1, 4, 1, tzinfo=timezone.utc)
    p = store.Preferences(critical=True, reports=True)
    assert not alerts.allowed(p, "critical", night)
    p.overnight = True
    assert alerts.allowed(p, "critical", night)
    assert not alerts.allowed(p, "important", night)
    assert not alerts.allowed(store.Preferences(), "behavior", night.replace(hour=12))


def test_feed_formats():
    raw = "<rss><channel><item><title>News</title><link>https://example.org/story</link><pubDate>Wed, 9 Dec 2026 19:00:00 GMT</pubDate></item></channel></rss>"
    assert list(feeds.parse("Fed", raw))[0][1] == "News"
    with pytest.raises(ValueError):
        list(feeds.parse("Fed", "<!DOCTYPE bad>" + raw))
    raw = "<tr><td>Jan. 13, 2026</td><td>08:30 AM</td></tr>"
    assert list(feeds.parse("BLS", raw))[0][0] == int(
        datetime(2026, 1, 13, 13, 30, tzinfo=timezone.utc).timestamp()
    )
    assert dialogue.classify("А по эфиру?", [dict(kind="journal|BTC|7|")])[:3] == (
        "journal",
        "ETH",
        7,
    )


def test_direct_messages_preserve_shortcuts(connect):
    with connect() as db:
        store.save(db, 53, store.Preferences())
    m = SimpleNamespace(
        chat=SimpleNamespace(id=53),
        from_user=SimpleNamespace(id=53),
        message_id=12,
        text="Анализ BTC",
    )
    assert not asyncio.run(assistant.chat_if_active(m, None))
    m.text = "По какой причине упал BTC?"
    assert asyncio.run(assistant.chat_if_active(m, None))
    with connect() as db:
        assert store.claim(db)[2] == m.text


def test_retry_order_and_deleted_conversation(connect):
    sent = []

    async def send(**kw):
        sent.append(kw["chat_id"])
        if len(sent) == 1:
            raise TimeoutError()

    async def run(fn, *args):
        return fn(*args)

    s = SimpleNamespace(
        notifier=SimpleNamespace(paused_users=set()),
        bot_instance=SimpleNamespace(send_message=send),
    )
    with connect() as db:
        store.save(db, 8, store.Preferences())
        for key in ("a", "b"):
            store.enqueue(db, 8, "Новости", key, "telegram")
        db.execute("UPDATE advisor_turns SET answer='ok',finished_at=now()")
        first = rt.deliverable(db)
        assert first and not rt.deliverable(db)
    with pytest.raises(TimeoutError):
        asyncio.run(rt.route_update(s, first, run))
    with connect() as db:
        db.execute("UPDATE advisor_turns SET send_after=now()")
        assert first == rt.deliverable(db)
    asyncio.run(rt.route_update(s, first, run))
    with connect() as db:
        second = rt.deliverable(db)
        assert second[0] != first[0]
        store.clear(db, 8)
    asyncio.run(rt.route_update(s, second, run))
    assert sent == [8, 8]


def test_morning_edition_uses_previous_delivery_and_reads_new_source(
    connect, monkeypatch
):
    at = datetime(2026, 12, 23, 8, 5, tzinfo=timezone.utc)
    now = int(at.timestamp())
    previous = now - 86400
    fed = (
        "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261222a.htm"
    )

    def release(timestamp, url):
        return dict(
            time=timestamp,
            source="Fed",
            url=url,
            title="English headline",
            coins=[],
            scheduled=False,
            date_only=False,
            official=True,
        )

    monkeypatch.setattr(
        briefing.feeds,
        "download",
        lambda url, **kwargs: (
            "<main><p>The Federal Reserve kept the federal funds rate at 4.25 percent. "
            "Officials emphasized persistent inflation and incoming data.</p></main>"
            if url == fed
            else pytest.fail("old or untrusted page fetched")
        ),
    )
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")

    def response(*args, **kwargs):
        source = json.loads(kwargs["json"]["input"])["articles"][0]
        assert "kept the federal funds rate" in source["text"]
        assert "English headline" not in source["text"]
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(
                        type="message",
                        content=[
                            dict(
                                type="output_text",
                                text="ФРС сохранила ставку на уровне 4,25%. В заявлении она подчеркнула, что инфляция остаётся высокой.",
                            )
                        ],
                    )
                ],
            ),
        )

    monkeypatch.setattr(briefing.requests, "post", response)

    with connect() as db:
        store.save(
            db,
            101,
            store.Preferences(reports=True, external=True, morning=8, watch="BTC", quiet_start=22, quiet_end=22),
        )
        db.execute(
            """INSERT INTO advisor_events(uid,event_key,kind,body,expires,sent)
                      VALUES(101,'am2026-12-22','reports','',now(),to_timestamp(%s))""",
            (previous,),
        )
        store.put_cache(
            db, "market", {"BTC": dict(at=now, price=47421.1, daily="D", change=5.53)}
        )
        store.put_cache(
            db,
            "intraday",
            {
                "BTC": dict(
                    at=now,
                    closes=[
                        [previous, 47039.3, 47039.3],
                        [now - 3600, 49000, 49583.9],
                        [now, 47421.1, 47600],
                    ],
                )
            },
        )
        store.put_cache(
            db,
            "news",
            dict(
                items=[
                    release(now - 3600, fed),
                    release(previous - 1, fed.replace("1222", "1209")),
                    release(now - 1800, "https://example.org/news"),
                ],
                failed=[],
            ),
        )
        store.put_cache(
            db,
            "briefing_bea",
            [
                dict(time=now + 3600, event="PCE"),
                dict(time=now + 7 * 86400, event="ВВП"),
            ],
        )
        alerts.evaluate(db, 101, now)
        alerts.evaluate(db, 101, now)
        assert (
            db.execute(
                "SELECT count(*) FROM advisor_events WHERE sent IS NULL"
            ).fetchone()[0]
            == 1
        )
        assert not rt.deliverable(db)
        pending = rt.deliverable(db, True)
        assert pending
        assert "С прошлого утреннего выпуска биткоин прибавил 0,81%" in pending[2]
        assert "49\u202f583,9 USDT" in pending[2]
        assert "5,53%" not in pending[2]
        assert (
            "ценовой индекс потребительских расходов" in pending[2]
            and "новую оценку роста" not in pending[2]
        )

    sent = []

    async def send(**kwargs):
        sent.append(kwargs["text"])

    async def run(fn, *args):
        return fn(*args)

    def in_db(fn, *args):
        with connect() as db:
            return fn(db, *args)

    monkeypatch.setattr(rt, "in_db", in_db)
    s = SimpleNamespace(
        notifier=SimpleNamespace(paused_users=set()),
        bot_instance=SimpleNamespace(send_message=send),
    )
    asyncio.run(rt.route_update(s, pending, run))
    assert "ФРС сохранила ставку на уровне 4,25%" in sent[0]
    assert all(value not in sent[0] for value in ("http", "English", "Баланс", "ADX"))


def test_briefing_does_not_take_republished_old_story_as_fresh(monkeypatch):
    monkeypatch.setattr(
        briefing.feeds,
        "download",
        lambda *a, **k: (
            '<script>{"datePublished":"2026-12-10T08:00:00Z"}</script>'
            "<main><p>Old coverage that was indexed again and cannot be described as news overnight.</p></main>"
        ),
    )
    start = int(datetime(2026, 12, 22, 19, tzinfo=timezone.utc).timestamp())
    article = {
        "url": "https://invezz.com/news/2026/12/10/bitcoin-story/",
        "official": False,
    }
    assert briefing._article(article, start, start + 43200) == ""


def test_alert_requires_two_snapshots_then_only_on_recurrence(connect, monkeypatch):
    data = dict(
        portfolio=dict(positions=[]),
        journal=None,
        news=[],
        alert={"stop1": "Стоп не подтверждён"},
    )
    monkeypatch.setattr(views, "dashboard", lambda *args: data)
    now = int(time.time())
    with connect() as db:
        fixture_view(db)

        def count():
            return db.execute("SELECT count(*) FROM advisor_events").fetchone()[0]

        for i, snapshot in enumerate([0, 0, 1, 1, 2, 3, 4]):
            data["account_at"] = now + snapshot
            alerts.evaluate(db, 101, now + i)
            assert count() == int(i >= 2)
        db.execute("UPDATE advisor_events SET sent=now()")
        data["alert"] = {}
        alerts.evaluate(db, 101, now + 10)
        data["alert"] = {"stop1": "Снова нет стопа"}
        for i in range(2):
            data["account_at"] += 1
            alerts.evaluate(db, 101, now + 11 + i)
        assert count() == 2
        store.reset_account(db, 101)
        assert not count()


def test_question_withdrawn_before_external_call(connect, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test")
    monkeypatch.setattr(
        dialogue, "explain", lambda *args: pytest.fail("deleted question reached model")
    )
    with connect() as db:
        store.save(db, 42, store.Preferences(external=True))
        store.enqueue(db, 42, "BTC за неделю", "b", "telegram")
        job = store.claim(db)
        store.clear(db, 42)
    dialogue.respond(connect, job)


@pytest.mark.parametrize(
    "question,expected",
    [
        ("Какая у меня цель?", "вести дневник"),
        ("Какие у меня цели на неделю?", "вести дневник"),
        ("Напомни мои торговые цели на месяц", "вести дневник"),
        ("Какие цели я указал в настройках?", "вести дневник"),
        ("Ты помнишь мою цель?", "вести дневник"),
        ("А цели?", "вести дневник"),
        ("Что ты знаешь о моём стиле торговли?", "среднесрочная"),
        ("Какой у меня торговый стиль?", "среднесрочная"),
        ("В каком стиле я торгую?", "среднесрочная"),
        ("А мой стиль?", "среднесрочная"),
        ("Какой у меня риск на сделку?", "0,75%"),
        ("Сколько я рискую в одной сделке?", "0,75%"),
        ("А какой лимит риска у меня на одну позицию?", "0,75%"),
        ("Риск на сделку", "0,75%"),
        ("А какой у меня процент риска на 1 сделку?", "0,75%"),
    ],
)
def test_saved_profile_answer_is_specific(question, expected):
    p = store.Preferences(
        goal="вести дневник", trading="среднесрочная", note="личная заметка", total=4
    )
    kind, coin, *_ = dialogue.classify(question, [dict(kind="journal|BTC|7|")])
    assert kind == "profile"
    assert coin is None
    answer = dialogue.evidence(kind, {"per_trade": 0.75}, p, coin, question)
    assert expected in answer
    assert "личная заметка" not in answer and "4%" not in answer
    assert sum(s in answer for s in (p.goal, p.trading, "0,75%")) == 1


@pytest.mark.parametrize(
    "question,kind",
    [
        ("Мой риск", "risk"),
        ("Какой риск по открытой позиции BTC?", "risk"),
        ("Какой риск в этой сделке?", "risk"),
        ("Какой риск на сделку по BTC сейчас?", "risk"),
        ("Что если увеличить риск на сделку до 2%?", "stress"),
        ("Запомни мой риск на сделку", "memory"),
        ("Как рассчитать риск на сделку?", "risk"),
        ("Что такое риск на сделку?", "risk"),
        ("Измени лимит риска на сделку", "memory"),
        ("Разбери мои сделки за неделю", "journal"),
        ("Определи мой стиль торговли по моим сделкам", "journal"),
        ("Какие цели по сигналу #45?", "signal"),
        ("Какие цели у BTC на неделю?", "market"),
        ("Какие цели у моей сделки?", "journal"),
        ("Какой у меня стиль ответов?", "chat"),
    ],
)
def test_profile_read_does_not_capture_other_requests(question, kind):
    assert dialogue.classify(question)[0] == kind


def test_market_question_after_personal_question():
    assert dialogue.classify("А по ETH?", [dict(kind="profile||7|")])[:2] == (
        "market",
        "ETH",
    )


def test_profile_questions_with_empty_journal(connect, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")
    monkeypatch.setattr(dialogue, "explain", lambda *a: pytest.fail("unexpected model"))
    p = store.Preferences(
        account=True, external=True, goal="соблюдать план", trading="внутри дня"
    )
    with connect() as db:
        fixture_view(db)
        store.save(db, 101, p)
        db.execute(
            "UPDATE advisor_accounts SET history_at=now(),history_from=now()-interval '30 days' WHERE uid=101"
        )
        db.execute("UPDATE user_profiles SET risk_pct=1.5 WHERE telegram_user_id=101")
        assert views.dashboard(db, 101, p)["journal"]["stats"]["count"] == 0

    def ask(question, origin):
        with connect() as db:
            store.enqueue(db, 101, question, str(uuid4()), origin)
            job = store.claim(db)
        dialogue.respond(connect, job)
        with connect() as db:
            turn = store.recent(db, 101, 1)[0]
            assert turn["kind"].startswith("profile|") and turn["model"] == "UCB"
            return turn["answer"]

    assert p.goal in ask("Какие у меня цели на неделю?", "web")
    assert p.trading in ask("Что ты знаешь о моём стиле торговли?", "telegram")
    assert "1,5%" in ask("Какой у меня риск на сделку?", "web")
    with connect() as db:
        db.execute("UPDATE user_profiles SET risk_pct=1 WHERE telegram_user_id=101")
    reply = ask("Мои цели, стиль торговли и риск на сделку", "telegram")
    assert p.goal in reply and p.trading in reply and "1%" in reply
    with connect() as db:
        assert store.profile(db, 101)[0] == p
        assert not db.execute("SELECT 1 FROM advisor_meter WHERE kind='llm'").fetchone()


@pytest.mark.parametrize(
    "comment,keeps_comment",
    [
        ("Лонг закрылся ниже входа. Для проверки риска нужен исходный стоп.", True),
        ("Лонг закрылся с убытком −3,21 USDC.", False),
        ("Лонг закрылся с убытком −3,2061 USDT.", False),
    ],
)
def test_journal_review_uses_one_owned_trade_and_current_risk(
    connect, monkeypatch, comment, keeps_comment
):
    monkeypatch.setattr(app, "telegram_user", lambda value: {"id": int(value)})
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")
    closed = int(time.time()) - 7 * 86400
    trade = dict(
        id="123",
        symbol="BTC-USDC",
        coin="BTC",
        side="LONG",
        currency="USDC",
        opened=closed - 86400,
        closed=closed,
        ts=closed,
        entry=46000,
        exit=45000,
        net=-3.2061,
    )
    with connect() as db:
        fixture_view(db)
        fixture_view(db, 102)
        store.save(
            db,
            101,
            store.Preferences(account=True, external=True, trading="среднесрочная"),
        )
        store.put_cache(db, "capabilities", {"openai": True, "trade_review": True})
        db.execute(
            """INSERT INTO advisor_usdc_history(uid,history_at,history_from) VALUES
            (101,now(),now()-interval '30 days')"""
        )
        for uid, ref, item in (
            (101, "BTC-USDC123", trade),
            (101, "BTC-USDC456", dict(trade, id="456", net=-8.7654)),
            (
                101,
                "BTC-USDT123",
                dict(trade, currency="USDT", symbol="BTC-USDT", net=-9.8765),
            ),
            (102, "BTC-USDC789", dict(trade, id="789", net=-6.5432)),
        ):
            db.execute(
                "INSERT INTO advisor_records(uid,category,ref,ts,fields) VALUES(%s,'trade',%s,%s,%s::jsonb)",
                (uid, ref, closed, json.dumps(item)),
            )

    real_explain = dialogue.explain
    mock_explanation(monkeypatch, comment)

    def explain(question, facts, prev, p, language, deep, kind, *args):
        assert "BTC-USDC LONG" in question and not prev
        assert kind == "trade_review" and p.trading == "среднесрочная"
        assert "-3.2061 USDC" in facts and "1,5%" in facts
        assert all(
            value not in facts for value in ("-8.7654", "-9.8765", "-6.5432", "USDT")
        )
        assert "исходный стоп и капитал" in facts
        return real_explain(question, facts, prev, p, language, deep, kind, *args)

    monkeypatch.setattr(dialogue, "explain", explain)
    with TestClient(app.app) as client:
        headers = {"X-Telegram-Init-Data": "101"}
        other = {"X-Telegram-Init-Data": "102"}
        api = "/api/assistant"
        trades = client.get(api, headers=headers).json()["journal_usdc"]["trades"]
        ref = next(row["review_ref"] for row in trades if row["id"] == "123")
        review = {"request_id": str(uuid4()), "trade_ref": ref}
        assert (
            client.post(api + "/trade-review", headers=other, json=review).status_code
            == 404
        )
        result = client.post(api + "/trade-review", headers=headers, json=review)
        assert result.is_success
        turn = result.json()["id"]
        assert (
            client.post(api + "/trade-review", headers=headers, json=review).json()[
                "id"
            ]
            == turn
        )
        with connect() as db:
            db.execute(
                "UPDATE user_profiles SET risk_pct=1.5 WHERE telegram_user_id=101"
            )
            job = store.claim(db)
        dialogue.respond(connect, job)
        path = f"{api}/answer/{turn}"
        assert client.get(path, headers=other).status_code == 404
        reply = client.get(path, headers=headers).json()
        if keeps_comment:
            assert reply["model"] == "gpt-6-luna"
            assert reply["answer"].startswith(comment + "\n\nBingX")
        else:
            assert reply["model"] == "UCB"
            assert comment not in reply["answer"]
            assert reply["answer"].startswith(
                "Средняя цена выхода ниже средней цены входа. Сделка завершилась убытком.\n\nBingX"
            )
        assert "Риск на сделку по текущим настройкам · 1,5%" in reply["answer"]
        assert "-3.2061 USDC" in reply["answer"]
        assert "исходный стоп и капитал" in reply["answer"]


def test_review_followups_keep_the_same_position_until_topic_changes(
    connect, monkeypatch
):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")
    closed = int(time.time()) - 60
    long = dict(
        id="123",
        symbol="BTC-USDC",
        currency="USDC",
        coin="BTC",
        side="LONG",
        entry=100,
        exit=95,
        net=-10,
        opened=closed - 3600,
        closed=closed,
        ts=closed,
    )
    short = dict(long, id="124", side="SHORT", exit=98, net=4)
    with connect() as db:
        fixture_view(db)
        store.save(
            db,
            101,
            store.Preferences(account=True, external=True, goal="Контроль риска"),
        )
        broker.write_records(
            db,
            101,
            {
                ("trade", "BTC-USDC123"): long,
                ("trade", "BTC-USDC124"): short,
                ("entry_risk", "BTC-USDC123"): dict(
                    ts=closed - 3590,
                    at=closed - 3590,
                    currency="USDC",
                    side="LONG",
                    entry=100,
                    stop=95,
                    qty=2,
                    equity=500,
                ),
            },
        )
    checked = []

    def explain(question, facts, previous, p, language, deep, kind, *_):
        if kind == "trade_review":
            assert not previous and p.goal == "Контроль риска"
            assert not ("BTC-USDC SHORT" in facts and "BTC-USDC LONG" in facts)
        checked.append((kind, question))
        return "Проверил факты по запросу.", "test-ai"

    monkeypatch.setattr(dialogue, "explain", explain)

    def ask(question="", ref=None):
        request = str(uuid4())
        with connect() as db:
            ident = store.enqueue(db, 101, question, request, "web", trade_ref=ref)
            job = store.claim(db)
        dialogue.respond(connect, job)
        with connect() as db:
            assert (
                store.enqueue(db, 101, question, request, "web", trade_ref=ref) == ident
            )
            return store.recent(db, 101, 1, context=True)[0]

    initial = ask(ref="BTC-USDC123")
    assert "Риск по первому снимку · 2% · выше текущего лимита" in initial["answer"]
    with connect() as db:
        db.execute("UPDATE user_profiles SET risk_pct=2.5 WHERE telegram_user_id=101")
    follow = ask("Почему риск получился таким?")
    assert follow["kind"].startswith("trade_followup|")
    assert follow["trade_ref"] == "BTC-USDC123"
    assert (
        "Риск по первому снимку · 2% · в пределах текущего лимита" in follow["answer"]
    )
    assert "Стоп на снимке · 95 USDC" in ask("А какой тут был стоп?")["answer"]
    assert ask("Создай калькулятор для этой сделки")["answer"] == topics.REFUSAL

    assert "BTC-USDC SHORT" in ask(ref="BTC-USDC124")["answer"]
    after_switch = ask("Какой был убыток по этой сделке?")
    assert (
        after_switch["trade_ref"] == "BTC-USDC124"
        and "Реализованный PnL · 4 USDC" in after_switch["answer"]
    )
    new_topic = ask("А что сейчас на рынке ETH?")
    assert new_topic["kind"].startswith("market|") and new_topic["trade_ref"] is None
    assert "BTC-USDC" not in new_topic["answer"]
    assert ("trade_review", "Почему риск получился таким?") in checked


def test_entry_risk_survives_updates_and_uses_current_limit(connect, monkeypatch):
    started = int(time.time())
    now = started + 10
    equity, stop_usdt, stop_usdc = "500", "95", "105"
    monkeypatch.setattr(broker, "time", SimpleNamespace(time=lambda: now))

    def read(_, path, **params):
        currency = params.get("currency", "USDT")
        symbol, side = (
            ("BTC-USDC", "SHORT") if currency == "USDC" else ("BTC-USDT", "LONG")
        )
        if path == broker.BAL:
            return [
                dict(asset=c, balance="900", equity=equity) for c in ("USDT", "USDC")
            ]
        if path == broker.POS:
            return [
                dict(
                    symbol=symbol,
                    positionSide=side,
                    positionId="123",
                    avgPrice="100",
                    positionAmt="2",
                    markPrice="100",
                )
            ]
        if path == broker.ORD:
            return [
                dict(
                    symbol=symbol,
                    positionID=ident,
                    positionSide=side,
                    side="BUY" if side == "SHORT" else "SELL",
                    type="STOP_MARKET",
                    status="NEW",
                    origQty="2",
                    stopPrice=stop_usdc if currency == "USDC" else stop_usdt,
                )
                for ident in ("999", "123")
            ]
        if path == broker.ASSET_MODE:
            return {"assetMode": "singleAssetMode"}
        if path == broker.CASH:
            return (
                [
                    dict(
                        asset=currency,
                        symbol=symbol,
                        income="-1",
                        incomeType="REALIZED_PNL",
                        time=(started + 100) * 1000,
                        tranId="close",
                    )
                ]
                if now >= started + 100
                else None
            )
        if path == broker.TRADES:
            if now < started + 100:
                return []
            return [
                dict(
                    positionId="123",
                    symbol=symbol,
                    positionSide=side,
                    avgPrice="100",
                    openTime=started * 1000,
                    updateTime=(started + 100) * 1000,
                    netProfit="-1",
                )
            ]
        assert path == broker.FILLS
        return []

    monkeypatch.setattr(broker.Reader, "get", read)
    with connect() as db:
        fixture_view(db)
    broker.update_account(connect, 101)
    now, equity, stop_usdt, stop_usdc = started + 150, "1000", "99", "101"
    broker.update_account(connect, 101)

    with connect() as db:
        db.execute("UPDATE user_profiles SET risk_pct=2 WHERE telegram_user_id=101")
        p, _ = store.profile(db, 101)
        trade = store.review_trade(db, 101, p, "BTC-USDC123")[0]
        assert trade["entry_risk"]["at"] == started + 10
        assert trade["entry_risk"]["equity"] == 500
        assert trade["entry_risk"]["stop"] == 105
        assert (
            store.review_trade(db, 101, p, "BTC-USDT123")[0]["entry_risk"]["stop"] == 95
        )
        store.enqueue(db, 101, "", str(uuid4()), "web", trade_ref="BTC-USDC123")
        job = store.claim(db)
    dialogue.respond(connect, job)
    with connect() as db:
        reply = store.recent(db, 101, 1)[0]["answer"]
        assert "Капитал фьючерсного счёта на снимке · 500 USDC" in reply
        assert "Расчётный убыток до стопа · 10 USDC" in reply
        assert "Риск по первому снимку · 2% · в пределах текущего лимита" in reply
        db.execute("UPDATE user_profiles SET risk_pct=1 WHERE telegram_user_id=101")
        store.enqueue(db, 101, "", str(uuid4()), "web", trade_ref="BTC-USDC123")
        job = store.claim(db)
    dialogue.respond(connect, job)
    with connect() as db:
        assert (
            "Риск по первому снимку · 2% · выше текущего лимита"
            in store.recent(db, 101, 1)[0]["answer"]
        )


@pytest.mark.parametrize(
    "updates,expected",
    [
        ({"at": 221}, "нет сохранённого снимка"),
        ({"at": 99}, "нет сохранённого снимка"),
        ({"stop": None}, "нет подтверждённого стопа на весь объём"),
        (
            {"mode": "multiAssetsMode", "equity": None},
            "Общий капитал в валюте сделки не подтверждён",
        ),
    ],
)
def test_review_does_not_compare_unverified_risk(updates, expected):
    sample = dict(
        at=110,
        currency="USDT",
        side="LONG",
        entry=100,
        stop=95,
        qty=2,
        equity=500,
        mode="singleAssetMode",
    )
    trade = dict(
        coin="BTC",
        side="LONG",
        opened=100,
        closed=1000,
        net=-1,
        entry_risk=dict(sample, **updates),
    )
    answer = dialogue.trade_text(trade, 1, store.Preferences())
    assert expected in answer
    assert "Риск по первому снимку" not in answer


def test_missing_personal_settings_are_not_inferred():
    q = "Моя цель, стиль торговли и риск на одну сделку"
    kind, coin, *_ = dialogue.classify(q)
    assert kind == "profile"
    answer = dialogue.evidence(kind, {"per_trade": None}, store.Preferences(), coin, q)
    assert answer.count("не указан") == 3 and "%" not in answer


def memory_ask(connect, q, uid=101, origin="web"):
    with connect() as db:
        store.enqueue(db, uid, q, str(uuid4()), origin)
        job = store.claim(db)
    dialogue.respond(connect, job)
    with connect() as db:
        return store.recent(db, uid, 1)[0]["answer"]


def _shadow_signal(db, symbol, key, *, source="scanner", previous=False):
    signal_id = db.execute(
        """INSERT INTO signals(symbol,side,confidence,price,entry,stop,tp1,tp2,
                               strategy_metadata,source,created_at)
           VALUES(%s,'SHORT',1,100,98,103,94,90,%s::jsonb,%s,
                  CASE WHEN %s THEN now()-interval '1 hour' ELSE now() END)
           RETURNING id""",
        (
            symbol,
            json.dumps({"version": "btc-4h-breakdown-stop-v1", "decision_key": key}),
            source,
            previous,
        ),
    ).fetchone()[0]
    db.execute(
        "INSERT INTO signal_lifecycle(signal_id,entry_expires_at) VALUES(%s,now()+interval '4 hours')",
        (signal_id,),
    )
    return signal_id


def test_signal_shadow_rechecks_only_current_automatic_signals(connect, monkeypatch):
    now = int(time.time())
    headline = {
        "title": "Published exchange update",
        "time": now - 20,
        "coins": ["BTC"],
        "source": "official",
        "scheduled": False,
        "date_only": False,
        "official": True,
        "url": "https://example.com/notice",
    }
    with connect() as db:
        btc = _shadow_signal(db, "BTC_USDT", "btc")
        _shadow_signal(db, "BTC_USDT", "btc", source="personal_scanner")
        _shadow_signal(db, "ETH_USDT", "manual", source="manual")
        _shadow_signal(db, "SOL_USDT", "old", previous=True)
        _shadow_signal(db, "XMR_USDT", "outside")
        store.put_cache(
            db, "market", {"BTC": dict(at=now - 5, daily="D", h4="R", volume=1.2)}
        )
        store.put_cache(
            db,
            "news",
            {
                "items": [
                    headline,
                    dict(headline, title="Future item", time=now + 3600),
                ],
                "failed": [],
            },
        )
    verdicts = iter(["wait", "send"])
    packets = []
    monkeypatch.setenv("OPENAI_API_KEY", "offline")

    def post(url, **options):
        request = options["json"]
        assert not request["store"]
        assert request["text"]["format"]["strict"]
        packets.append(json.loads(request["input"]))
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(
                                    {
                                        "decision": next(verdicts),
                                        "reason": "Проверка",
                                        "evidence": ["market-BTC", "news-1"],
                                    }
                                ),
                            }
                        ],
                    }
                ],
            },
        )

    monkeypatch.setattr(advisor_signal_shadow.requests, "post", post)
    assert advisor_signal_shadow.step(connect) == {"decision": "wait"}
    assert advisor_signal_shadow.step(connect) is None
    with connect() as db:
        db.execute(
            "UPDATE advisor_signal_shadow_reviews SET next_check_at=now()-interval '1 second' WHERE signal_id=%s",
            (btc,),
        )
    assert advisor_signal_shadow.step(connect) == {"decision": "send"}
    assert advisor_signal_shadow.step(connect) is None
    assert list(packets[0]["news"].values()) == [headline]
    assert packets[0]["signal"]["prices"]["entry"] == "98"
    assert packets[0]["market"]["market-BTC"]["daily"] == "D"
    with connect() as db:
        assert db.execute(
            "SELECT decision FROM advisor_signal_shadow_reviews ORDER BY attempt"
        ).fetchall() == [("wait",), ("send",)]
        assert db.execute("SELECT count(*) FROM signals").fetchone()[0] == 5
        assert not db.execute("SELECT 1 FROM user_signal_access").fetchone()
        assert advisor_signal_shadow.report(db)["overall"]["timely_decisions"] == {
            "send": 1
        }
    assert btc in [
        r["id"] for r in group_shadow._load_pending(os.environ["DATABASE_URL"], 50)
    ]


def test_signal_shadow_report_excludes_late_approval_and_missing_costs(connect):
    with connect() as db:
        first = _shadow_signal(db, "BTC_USDT", "one")
        second = _shadow_signal(db, "ETH_USDT", "two")
        third = _shadow_signal(db, "SOL_USDT", "three")
        fourth = _shadow_signal(db, "BTC_USDT", "four")
        created = db.execute("SELECT now()").fetchone()[0]
        entry = created + timedelta(minutes=2)
        db.execute(
            """UPDATE signal_lifecycle SET status='stopped',entry_hit_at=%s
               WHERE signal_id=ANY(%s)""",
            (entry, [first, second, third, fourth]),
        )
        for signal_id, verdict, when in (
            (first, "wait", entry - timedelta(seconds=10)),
            (second, "send", entry - timedelta(seconds=6)),
            (third, "send", entry),
            (fourth, "skip", entry - timedelta(seconds=5)),
        ):
            db.execute(
                """INSERT INTO advisor_signal_shadow_reviews(signal_id,attempt,decision,decided_at)
                   VALUES(%s,1,%s,%s)""",
                (signal_id, verdict, when),
            )
        db.execute(
            """INSERT INTO advisor_signal_shadow_reviews(signal_id,attempt,decision,decided_at)
               VALUES(%s,2,'send',%s)""",
            (first, entry + timedelta(seconds=10)),
        )
        for signal_id, net in ((first, -1.1), (second, 1.8), (third, 2.4)):
            db.execute(
                """INSERT INTO group_shadow_results(signal_id,model_version,strategy_version,
                       catalog_version,asset_group,side,signal_created_at,lifecycle_updated_at,
                       lifecycle_status,entered_at,closed_at,outcome,cost_status,net_r)
                   SELECT signal_id,%s,'fixture','fixture','fixture','short',%s,updated_at,status,
                       entry_hit_at,entry_hit_at+interval '1 hour','stopped_before_tp1','complete',%s
                   FROM signal_lifecycle WHERE signal_id=%s""",
                (group_shadow.MODEL_VERSION, created, net, signal_id),
            )
        result = advisor_signal_shadow.report(db)["overall"]
    assert result["timely_decisions"] == {"wait": 1, "send": 1, "skip": 1, "none": 1}
    assert result["baseline_all"]["net_r"] == 3.1
    assert result["baseline_paired"]["net_r"] == 0.7
    assert result["ai_paired"]["net_r"] == 1.8
    assert result["net_r_delta"] == 1.1 and result["losing_trades_withheld"] == 1
    assert result["complete_unpaired"] == 1


def test_crypto_media_keeps_relevant_timestamped_metadata():
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc).timestamp()
    entry = {
        "title": "Solana validator software update",
        "url": "https://news.example.com/report",
        "seendate": "20261222T115000Z",
        "body": "Full article content is not copied.",
    }
    result = advisor_signal_media.headlines(
        "SOL",
        [
            entry,
            dict(entry, url="https://other.example.com/duplicate"),
            dict(entry, title="Solana future story", seendate="20261222T121500Z"),
            dict(
                entry,
                title="Solana from restricted publisher",
                url="https://news.cointelegraph.com/a",
            ),
            dict(entry, title="Ethereum validator update"),
            dict(entry, title="Solana insecure URL", url="http://news.example.com/b"),
        ],
        now,
    )
    assert result == [
        {
            "title": entry["title"],
            "url": entry["url"],
            "publisher": "news.example.com",
            "indexed_at": int(now) - 600,
        }
    ]


def test_media_shadow_pairs_frozen_market_and_keeps_baseline_decision(
    connect, monkeypatch
):
    now = int(time.time())
    article = {
        "title": "Bitcoin ETF decision reported",
        "indexed_at": now - 10,
        "publisher": "example.com",
        "url": "https://example.com/btc",
    }
    with connect() as db:
        signal_id = _shadow_signal(db, "BTC_USDT", "media")
        store.put_cache(db, "market", {"BTC": {"at": now - 8, "daily": "U", "h4": "R"}})
        store.put_cache(db, "news", {"items": [], "failed": []})
        store.put_cache(
            db,
            advisor_signal_media.CACHE,
            {
                "batches": [now - 900],
                "feeds": {"BTC": [dict(article, retrieved_at=now - 2)]},
            },
        )
    monkeypatch.setenv("UCB_AI_SHADOW_MEDIA", "1")
    packets = []

    def review(packet):
        packets.append(packet)
        if "media-1" in packet["news"]:
            return "wait", "Нужна реакция цены", ["market-BTC", "media-1"]
        return "send", "План подтверждён", ["market-BTC"]

    monkeypatch.setattr(advisor_signal_shadow, "review", review)
    assert advisor_signal_shadow.step(connect) == {"decision": "send"}
    # A fresh quote after the first review must not leak into its paired comparison.
    with connect() as db:
        store.put_cache(db, "market", {"BTC": {"at": now - 1, "daily": "D", "h4": "D"}})
    assert advisor_signal_media.compare_next(connect, review) == "wait"
    assert advisor_signal_media.compare_next(connect, review) is None
    assert packets[0]["news"] == {}
    assert all(
        packets[0][key] == packets[1][key] for key in packets[0] if key != "news"
    )
    assert packets[1]["news"]["media-1"]["indexed_by"] == advisor_signal_media.DATASET
    with connect() as db:
        assert db.execute(
            "SELECT decision FROM advisor_signal_shadow_reviews WHERE signal_id=%s",
            (signal_id,),
        ).fetchone() == ("send",)
        assert db.execute(
            "SELECT status FROM signal_lifecycle WHERE signal_id=%s",
            (signal_id,),
        ).fetchone() == ("waiting_entry",)
        result = advisor_signal_shadow.report(db)["media_comparison"]["coins"]["BTC"]
        assert result["transitions"] == {"send -> wait": 1}
        assert result["changed"] == 1 and result["cited_media_changes"] == 1


def test_media_feed_backs_off_after_throttle(connect, monkeypatch):
    calls = []
    latest = int(time.time()) // 900 * 900

    def throttled(batch):
        calls.append(batch)
        raise advisor_signal_media.requests.HTTPError(
            response=SimpleNamespace(status_code=429, headers={"Retry-After": "600"})
        )

    monkeypatch.setattr(advisor_signal_media, "_latest", lambda: latest)
    monkeypatch.setattr(advisor_signal_media, "fetch", throttled)
    assert advisor_signal_media.refresh(connect)["error"] == "http_429"
    assert advisor_signal_media.refresh(connect) is None
    assert calls == [latest]
    with connect() as db:
        cache = store.cache(db, advisor_signal_media.CACHE, 300)
        assert cache["retry_after"] > time.time() + 590
        assert (
            advisor_signal_media.snapshot(db, "BTC", datetime.now(timezone.utc)) == {}
        )


def test_media_feed_ignores_future_index_and_falls_back_for_missing_archive(connect, monkeypatch):
    latest = int(time.time()) // 900 * 900
    calls = []

    def fetch(batch):
        calls.append(batch)
        if batch == latest:
            raise advisor_signal_media.requests.HTTPError(
                response=SimpleNamespace(status_code=404, headers={})
            )
        return dict.fromkeys(advisor_signal_media.COINS, [])

    monkeypatch.setattr(advisor_signal_media, "_latest", lambda: latest + 900)
    monkeypatch.setattr(advisor_signal_media, "fetch", fetch)
    assert advisor_signal_media.refresh(connect)["missing_archive"]
    assert advisor_signal_media.refresh(connect)["batch"] == latest - 900
    assert calls == [latest, latest - 900]
    with connect() as db:
        cache = store.cache(db, advisor_signal_media.CACHE, 300)
        assert cache["batches"] == [latest - 900]
        assert cache["missing_batches"][str(latest)] > time.time()
        assert not cache.get("retry_after")


def test_topic_limit_blocks_unrelated_requests_and_preserves_trading(
    connect, monkeypatch, overview_rows, position, order
):
    profile = store.Preferences(
        account=True, external=True, long_memory=True, total=1.5
    )
    snapshot = risk.portfolio({"balance": 1000, "equity": 1000}, [position], [order])
    with connect() as db:
        fixture_view(db)
        store.save(db, 101, profile)
        seed_memory_trades(db)
        store.put_cache(db, "market", overview_rows)
        db.execute(
            "UPDATE advisor_accounts SET snapshot=%s::jsonb,as_of=now() WHERE uid=101",
            (json.dumps(snapshot),),
        )
    calls = []
    monkeypatch.setenv("OPENAI_API_KEY", "offline")

    def explain(q, facts, previous, *args, **kwargs):
        calls.append((q, facts, [x["question"] for x in previous]))
        return "Проверил сводку.", "offline-test"

    monkeypatch.setattr(dialogue, "explain", explain)
    with monkeypatch.context() as blocked:
        blocked.setattr(
            views, "dashboard", lambda *args: pytest.fail("unrelated account read")
        )
        assert memory_ask(connect, "создай калькулятор") == topics.REFUSAL
    assert topics.request("Что скажешь по этому поводу?") is None
    assert topics.request("Что с XMR?") == "Что с XMR?"
    assert not calls
    assert "Рынок ·" in memory_ask(connect, "Рынок BTC")
    assert "Рынок ·" in memory_ask(connect, "А почему?")
    assert (
        memory_ask(connect, "А как сварить пасту?", origin="telegram") == topics.REFUSAL
    )
    assert (
        memory_ask(connect, "Запомни мой рецепт супа", origin="voice") == topics.REFUSAL
    )
    assert len(calls) == 2

    mixed = "Создай калькулятор для BTC и покажи мои сделки BingX"
    assert "Результат закрытых позиций" in memory_ask(connect, mixed)
    assert calls[-1][0] == "покажи мои сделки BingX"
    assert "Результат закрытых позиций" in memory_ask(
        connect, "Что скажешь по этому поводу?"
    )
    assert calls[-1][0] == "Что скажешь по этому поводу?"
    assert "покажи мои сделки BingX" in calls[-1][2]
    assert "калькулятор" not in str(calls).lower()

    stress = memory_ask(connect, "Что если добавить риск 1%?")
    assert "составит 2% баланса, или 20 USDT" in stress
    assert "Личный лимит 1.5% превышен." in stress
    with connect() as db:
        assert not memory.snapshot(db, 101, profile)["items"]


def test_model_topic_refusal_does_not_append_the_market_card(
    connect, monkeypatch, overview_rows
):
    with connect() as db:
        store.save(db, 101, store.Preferences(external=True))
        store.put_cache(db, "market", overview_rows)
    mock_explanation(monkeypatch, topics.REFUSAL_MARKER)
    assert (
        memory_ask(connect, "Рынок BTC: подбери костюм для трейдера.") == topics.REFUSAL
    )
    with connect() as db:
        turn = store.recent(db, 101, 1)[0]
        assert turn["kind"] == "out_of_scope||30|" and turn["model"] == "UCB"


def test_memory_outlives_chat_and_reaches_model_only_as_context(
    connect, monkeypatch, overview_rows
):
    p = store.Preferences(
        long_memory=True,
        external=True,
        watch="BTC",
        goal="Соблюдать план",
        note="Проверять объём",
    )
    with connect() as db:
        store.save(db, 101, p)
        store.put_cache(db, "market", overview_rows)
    calls = []
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")

    def reply(url, **kw):
        calls.append(kw["json"])
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(
                        type="message",
                        content=[dict(type="output_text", text="Помню твой план.")],
                    )
                ],
            ),
        )

    monkeypatch.setattr(dialogue.requests, "post", reply)
    assert "Запомнил" in memory_ask(connect, "Моя цель — следить за дисциплиной")
    assert "Привычка" in memory_ask(connect, "Я обычно торгую утром", origin="voice")
    assert "Ошибка" in memory_ask(
        connect, "Запомни, я слишком рано закрываю позицию", origin="telegram"
    )
    assert "уже есть" in memory_ask(connect, "Запомни, я обычно торгую утром")
    memory_ask(connect, "Запомни, я часто торгую DOT")
    assert not calls
    with connect() as db:
        assert store.profile(db, 101)[0] == p
        db.execute("UPDATE advisor_turns SET created_at=now()-interval '31 days'")
        store.purge(db)
        assert not store.recent(db, 101)
        assert len(memory.snapshot(db, 101, p)["items"]) == 4
    assert "дисциплиной" in memory_ask(connect, "Какие у меня цели?")
    assert "слишком рано" in memory_ask(connect, "Какие ошибки я повторяю?")
    with connect() as db:
        store.clear(db, 101)
    assert "Помню твой план" in memory_ask(connect, "Обзор рынка", origin="telegram")
    assert len(calls) == 1
    packet = json.loads(calls[0]["input"])
    ctx = packet["long_term"]
    assert {x["type"] for x in ctx["user_statements"]} == {"goal", "habit", "mistake"}
    assert "DOT" not in calls[0]["input"] and not packet["past"]
    assert "дисциплиной" not in packet["verified"] + calls[0]["instructions"]
    assert all("id" not in x for x in ctx["user_statements"])
    assert not ctx["historical_observations"]


@pytest.mark.parametrize(
    "q",
    [
        "Я часто торгую ночью?",
        "Я часто держу телефон в руках",
        "У меня была убыточная сделка вчера",
        "Как избавиться от плохой привычки?",
        "Если я часто захожу повторно, это плохо?",
        "Не запоминай, я часто торгую ночью",
        "Моя цель — что мне делать?",
        "Запомни мой риск на сделку?",
        "Запомни " + ("длинная фраза " * 30),
    ],
)
def test_memory_does_not_turn_questions_into_facts(connect, q):
    p = store.Preferences(long_memory=True)
    with connect() as db:
        store.save(db, 101, p)
    memory_ask(connect, q)
    with connect() as db:
        assert not memory.snapshot(db, 101, p)["items"]


def test_memory_settings_and_private_erasure(connect, monkeypatch):
    monkeypatch.setattr(app, "telegram_user", lambda value: {"id": int(value)})
    api = "/api/assistant"
    h = {"X-Telegram-Init-Data": "101"}
    other = {"X-Telegram-Init-Data": "102"}
    with TestClient(app.app) as client:
        assert client.delete(api + "/memory").status_code == 401
        for header in (h, other):
            assert client.put(
                api + "/settings",
                headers=header,
                json={"long_memory": True, "goal": "По плану"},
            ).is_success
        memory_ask(connect, "Запомни, я часто вхожу на откате")
        memory_ask(connect, "Запомни, я обычно торгую вечером", uid=102)
        path = api + "/memory"
        item = client.get(api, headers=h).json()["long_term"]["items"][0]
        assert "откате" in item["body"]
        assert (
            client.delete(path + "/" + str(item["id"]), headers=other).status_code
            == 404
        )
        assert "откате" in memory_ask(connect, "Что ты обо мне помнишь?")
        assert client.delete(path + "/" + str(item["id"]), headers=h).is_success
        with connect() as db:
            assert not store.recent(db, 101, context=True)
            assert store.recent(db, 101)
        assert "откате" not in memory_ask(connect, "Что ты обо мне помнишь?")
        memory_ask(connect, "Запомни, я часто торгую ночью")
        assert client.delete(path, headers=h).is_success
        assert not client.get(api, headers=h).json()["long_term"]["items"]
        assert client.get(api, headers=h).json()["settings"]["goal"] == "По плану"
        assert len(client.get(api, headers=other).json()["long_term"]["items"]) == 1
        assert client.delete(api, headers=other).is_success
        with connect() as db:
            assert not db.execute(
                "SELECT 1 FROM advisor_memories WHERE uid=102"
            ).fetchone()


def test_memory_off_revokes_pending_writes_and_rejects_secrets(connect):
    p = store.Preferences(long_memory=True)
    with connect() as db:
        store.save(db, 101, p)
        for text in (
            "Запомни мой пароль abc",
            "Запомни мой API key hello",
            "Запомни https://example.org/",
        ):
            with pytest.raises(ValueError):
                store.enqueue(db, 101, text, str(uuid4()), "telegram")
    memory_ask(connect, "Моя цель — торговать реже")
    memory_ask(connect, "Моя новая цель — вести дневник")
    with connect() as db:
        saved = memory.snapshot(db, 101, p)["items"]
        assert len(saved) == 1 and "вести дневник" in saved[0]["body"]
        store.enqueue(db, 101, "Запомни, я торгую на выходных", "pending", "telegram")
        job = store.claim(db)
        store.save(db, 101, store.Preferences(memory=False, long_memory=True))
        assert not store.profile(db, 101)[0].long_memory
    dialogue.respond(connect, job)
    with connect() as db:
        assert not db.execute("SELECT 1 FROM advisor_memories").fetchone()
        assert not store.recent(db, 101)


def test_pending_before_memory_reset_cannot_restore_user_statement(connect):
    p = store.Preferences(long_memory=True)
    with connect() as db:
        store.save(db, 101, p)
        store.enqueue(db, 101, "Запомни, я торгую по выходным", "old", "telegram")
        memory.erase(db, 101)
        job = store.claim(db)
    dialogue.respond(connect, job)
    with connect() as db:
        assert not memory.snapshot(db, 101, p)["items"]
        assert "не сохранена" in store.recent(db, 101)[0]["answer"]
    memory_ask(connect, "Запомни, я обычно проверяю ключевые уровни")
    assert "ключевые уровни" in memory_ask(connect, "Покажи память")
    assert "ключевые уровни" not in memory_ask(connect, "Какие ошибки повторяются?")


def memory_trade_records(days):
    records = {}
    for i in range(days):
        start = (int(time.time()) // 86400 - i - 2) * 86400
        for j in range(2):
            t = start + 300 * j
            ref = str(t)
            records["trade", ref] = dict(
                id=ref,
                coin="BTC",
                side="LONG",
                net=-1 if not j else 2,
                ts=t + 100,
                opened=t,
                closed=t + 100,
                phase="D",
                over=True,
                initial="partial",
            )
    return records


def seed_memory_trades(db, days=3):
    broker.write_records(db, 101, memory_trade_records(days))
    db.execute(
        "UPDATE advisor_accounts SET history_at=now(),history_from=now()-interval '30 days' WHERE uid=101"
    )


def test_memory_rebuilds_on_bingx_sync_without_duplicate_observations(
    connect, monkeypatch
):
    p = store.Preferences(account=True, long_memory=True)
    with connect() as db:
        fixture_view(db)
        store.save(db, 101, p)
    monkeypatch.setattr(
        broker, "snapshot", lambda _: dict(positions=[], balance=100, equity=100)
    )
    monkeypatch.setattr(
        broker, "history", lambda *args: (memory_trade_records(3), True)
    )
    for _ in range(2):
        broker.update_account(connect, 101)
        with connect() as db:
            data = memory.snapshot(db, 101, p)
            repeat = next(x for x in data["patterns"] if x["key"] == "repeat")
            assert (repeat["n"], repeat["total"], repeat["days"]) == (3, 6, 3)
            assert "Повторный вход" in str(memory.context(data, "Повторный вход"))
            db.execute(
                "UPDATE advisor_accounts SET history_at=now()-interval '5 minutes'"
            )


def test_confirmed_patterns_rebuild_replay_retention_and_account_reset(
    connect, monkeypatch
):
    p = store.Preferences(account=True, long_memory=True)
    with connect() as db:
        fixture_view(db)
        seed_memory_trades(db, 2)
        store.save(db, 101, p)
        assert not memory.snapshot(db, 101, p)["patterns"]
        seed_memory_trades(db)
        memory.learn(db, 101)
        snapshot = memory.snapshot(db, 101, p)
        repeated = next(x for x in snapshot["patterns"] if x["key"] == "repeat")
        assert (
            repeated["n"],
            repeated["total"],
            repeated["days"],
            repeated["losses"],
        ) == (3, 6, 3, 0)
        assert {"over", "stop", "counter", "short_hold"} <= {
            x["key"] for x in snapshot["patterns"]
        }
        for _ in range(2):
            seed_memory_trades(db)
            memory.learn(db, 101)
        assert memory.snapshot(db, 101, p) == snapshot
        assert not memory.snapshot(db, 101, p, ["ETH"])["patterns"]
        assert not memory.snapshot(db, 101, p, ["BTC"], "SHORT")["patterns"]
        db.execute("UPDATE advisor_accounts SET history_error=true")
        db.execute("DELETE FROM advisor_records WHERE category='trade'")
        memory.learn(db, 101)
        assert memory.snapshot(db, 101, p) == snapshot
    reply = memory_ask(connect, "Какие ошибки я повторяю?")
    assert "Повторный вход" in reply and "не доказывает" in reply
    with connect() as db:
        db.execute("UPDATE advisor_memory_days SET day=day-100")
        db.execute("UPDATE advisor_accounts SET history_error=false")
        memory.learn(db, 101)
        store.purge(db)
        assert memory.snapshot(db, 101, p)["patterns"]
        db.execute("UPDATE advisor_memory_days SET day=day-366")
        store.purge(db)
        assert not db.execute("SELECT 1 FROM advisor_memory_days").fetchone()
        seed_memory_trades(db)
        memory.learn(db, 101)
        store.reset_account(db, 101)
        assert not db.execute("SELECT 1 FROM advisor_memory_days").fetchone()


def test_erased_patterns_do_not_reappear_on_next_import(connect):
    p = store.Preferences(account=True, long_memory=True)
    with connect() as db:
        fixture_view(db)
        seed_memory_trades(db)
        store.save(db, 101, p)
        assert memory.snapshot(db, 101, p)["patterns"]
        memory.erase(db, 101)
        seed_memory_trades(db)
        memory.learn(db, 101)
        assert not memory.snapshot(db, 101, p)["patterns"]
        assert len(broker.activity(db, 101, "trade", 0)) == 6


@pytest.mark.parametrize(
    "q",
    [
        "Если я часто захожу в лонг, что будет?",
        "Мой друг говорит, что я слишком рано закрываю сделки.",
        "Мой друг часто заходит в сделки после стопа.",
        "Забудь, что я часто торгую ночью.",
        "Я обычно торгую ночью. Не запоминай это.",
        "Я обычно торгую ночью? Что с рынком?",
        "Я больше не торгую по ночам.",
        "Я вчера открыл сделку на ETH.",
        "Раньше я часто увеличивал риск после убытка.",
        "Я обычно торгую утром, мой пароль example",
        "Допустим, я хочу увеличить риск после убытка",
        "Она написала «Я торгую только ночью».",
        "Пример. «Я часто торгую утром».",
        "Хочу узнать свой риск на сделку",
        "Я часто забываю телефон дома",
        "Хочу сделать ремонт",
    ],
)
def test_portrait_rejects_nonfacts(q):
    assert not portrait.candidates(q)
    assert memory.intent(q) != "remember"


def test_automatic_profile_scoped_to_real_market_evidence(connect):
    p = store.Preferences(
        account=True,
        long_memory=True,
        goal="Перестать превышать риск",
        experience="1–3 года",
    )
    with connect() as db:
        fixture_view(db)
        records = memory_trade_records(3)
        for row in records.values():
            row.update(
                size=100 if row["net"] < 0 else 200, leverage=2 if row["net"] < 0 else 4
            )
        broker.write_records(db, 101, records)
        db.execute(
            "UPDATE advisor_accounts SET history_at=now(),history_from=now()-interval '30 days'"
        )
        store.save(db, 101, p)
    q = "После убытка на BTC я часто повышаю плечо в лонге."
    assert "Добавил в портрет" in memory_ask(connect, q, origin="telegram")
    memory_ask(connect, "После убытка на ETH я часто захожу снова.", origin="voice")
    memory_ask(
        connect, "После убытка на BTC в шорт я обычно увеличиваю размер позиции."
    )
    memory_ask(connect, "Постоянно увеличиваю размер позиции после убытка на BTC.")
    memory_ask(connect, q.upper())
    with connect() as db:
        data = memory.snapshot(db, 101, p)
        assert len(data["items"]) == 4 and all(x["automatic"] for x in data["items"])
        assert (
            "Превыш" in data["goal_comparison"]
            or "выше личного" in data["goal_comparison"]
        )
        comparisons = {i["body"]: i["comparison"] for i in data["items"]}
        assert "BTC LONG · Рост плеча" in comparisons[q[:-1]]
        assert (
            "3 из 6" in comparisons[q[:-1]] and "убыточных — 0" in comparisons[q[:-1]]
        )
        assert any("Рост размера" in v for v in comparisons.values())
        assert all(
            v.startswith("Недостаточно")
            for k, v in comparisons.items()
            if "ETH" in k or "шорт" in k
        )
        btc = memory.snapshot(db, 101, p, ("BTC",), "LONG")
        assert len(btc["items"]) == 2
        packet = memory.context(btc, "Почему я увеличиваю плечо?")
        assert "Рост плеча" in packet["user_statements"][0]["related_bingx"]
        assert "ETH" not in str(packet) and "шорт" not in str(packet)
        store.clear(db, 101)
    answer = memory_ask(connect, "Мой портрет")
    assert "Опыт · 1–3 года" in answer and p.goal in answer and "3 из 6" in answer
    assert "не доказывает" in answer
    with connect() as db:
        store.reset_account(db, 101)
        p, _ = store.profile(db, 101)
        data = memory.snapshot(db, 101, p)
        assert len(data["items"]) == 4 and not data["patterns"]
        assert all(not x["comparison"] for x in data["items"])
        assert "goal_comparison" not in data


def test_portrait_separates_mixed_messages_and_preserves_profile(connect):
    p = store.Preferences(long_memory=True, goal="Управлять риском", watch="ETH")
    with connect() as db:
        store.save(db, 101, p)
    reply = memory_ask(
        connect,
        "Хочу научиться соблюдать риск на сделку. Мне сложно вовремя закрыть убыточную позицию. Я обычно торгую утром. Какой у меня стиль торговли?",
    )
    assert "Добавил в портрет" in reply and "стиль" in reply.lower()
    with connect() as db:
        assert store.profile(db, 101)[0] == p
        data = memory.snapshot(db, 101, p)
        assert {x["kind"] for x in data["items"]} == {"goal", "mistake", "habit"}
        assert "Какой" not in str(data)
    assert "Добавил" not in memory_ask(connect, "Я обычно торгую утром.")
    assert "Мне сложно" in memory_ask(connect, "Какие ошибки я повторяю?")
    assert p.goal in memory_ask(connect, "Покажи память")


def test_portrait_backfill_only_retained_user_text_once_and_respects_reset(connect):
    p = store.Preferences(long_memory=True)
    with connect() as db:
        store.save(db, 101, store.Preferences())
        store.save(db, 102, store.Preferences())
        for idx, question in enumerate(
            [
                "Какой у меня риск на сделку?",
                "После убытка я часто захожу снова на ETH.",
                "Хочу научиться соблюдать дисциплину.",
                "Я часто торгую на SOL.",
                "Я обычно торгую на BTC.",
            ]
        ):
            db.execute(
                """INSERT INTO advisor_turns(uid,request_id,origin,question,answer,kind,created_at,finished_at)
              VALUES(%s,%s,'web',%s,'Я обычно торгую в выходные','chat||30|',
              now()-interval '1 day'*%s,now())""",
                (102 if idx == 4 else 101, str(idx), question, 31 if idx == 3 else 2),
            )
        store.save(db, 101, p)
        memory.review_pending(db)
        memory.review_pending(db)
        items = memory.snapshot(db, 101, p)["items"]
        assert len(items) == 2 and {x["kind"] for x in items} == {"goal", "habit"}
        assert "выходные" not in str(items) and "SOL" not in str(items)
        assert not db.execute("SELECT 1 FROM advisor_memories WHERE uid=102").fetchone()
        memory.erase(db, 101)
        memory.review_pending(db)
        assert not memory.snapshot(db, 101, p)["items"]
        store.save(db, 102, p)
        memory.erase(db, 102)
        memory.review_pending(db)
        assert not memory.snapshot(db, 102, p)["items"]


def test_automatic_portrait_model_only_selects_source_text(
    connect, monkeypatch, overview_rows
):
    p = store.Preferences(external=True, long_memory=True, watch="BTC")
    with connect() as db:
        store.save(db, 101, p)
        store.put_cache(db, "market", overview_rows)
    calls = []
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test")

    def reply(url, **kw):
        body = kw["json"]
        packet = json.loads(body["input"])
        calls.append(packet)
        text = "Учитываю это при разборе."
        if "candidate_clauses" in packet:
            assert body["text"]["format"]["type"] == "json_object"
            assert packet.get("response_format") == "json"
            text = json.dumps(
                dict(
                    answer=text,
                    selections=[
                        dict(index=0, kind="habit", text="invented"),
                        dict(index=0, kind="goal"),
                        dict(index=-1, kind="goal"),
                        dict(index=15, kind="mistake"),
                        dict(index=True, kind="goal"),
                    ],
                )
            )
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(type="message", content=[dict(type="output_text", text=text)])
                ],
            ),
        )

    monkeypatch.setattr(dialogue.requests, "post", reply)
    quote = "У меня в торговле заведено проверять объем перед входом"
    result = memory_ask(connect, quote + ". Что с рынком?")
    assert len(calls) == 1 and calls[0]["candidate_clauses"] == [quote]
    assert "Учитываю" in result and "Добавил" in result and "invented" not in result
    with connect() as db:
        assert [x["body"] for x in memory.snapshot(db, 101, p)["items"]] == [quote]
        store.clear(db, 101)
    memory_ask(connect, "Обзор рынка")
    sent = calls[-1]
    assert sent["long_term"]["user_statements"] == [dict(type="habit", text=quote)]
    assert not sent["past"] and quote not in sent["verified"]


ETH_DIFFICULTY = "Мне сложно вовремя закрывать убыточные сделки по ETH"
BTC_REVIEW = (
    "Разбери мои сделки по BTC за неделю. Над чем мне стоит поработать "
    "с учётом того, что ты обо мне знаешь?"
)


@pytest.mark.parametrize(
    "question,expected",
    [
        (BTC_REVIEW, ("journal", "BTC", 7)),
        (
            "С учётом всего, что ты помнишь обо мне, разбери сделки ETH SHORT за 14 дней",
            ("journal", "ETH", 14),
        ),
        (
            "Проанализируй мой портрет и мои сделки по BTC за неделю",
            ("journal", "BTC", 7),
        ),
        ("Учитывая мой портрет трейдера, разбери рынок SOL", ("market", "SOL", 30)),
        (
            "Оцени риск по открытой позиции ETH с учётом того, что ты знаешь обо мне",
            ("risk", "ETH", 30),
        ),
        (
            "Разбери сделки за неделю, учитывая мои привычки и повторяющиеся ошибки",
            ("journal", None, 7),
        ),
        (
            "Разбери мои сделки по BTC с учётом того, что ты обо мне помнишь",
            ("journal", "BTC", 30),
        ),
    ],
)
def test_portrait_reference_keeps_main_request(question, expected):
    assert memory.intent(question) is None
    assert dialogue.classify(question)[:3] == expected


def test_portrait_reference_in_followup_and_direct_reads():
    prev = [dict(kind="journal|ETH|7|")]
    for q in [
        "А с учётом того, что ты обо мне знаешь?",
        "А если учитывать мой портрет?",
    ]:
        assert memory.intent(q) is None
        assert dialogue.classify(q, prev)[:3] == ("journal", "ETH", 7)
    for q in [
        "Что ты обо мне знаешь?",
        "Что ты помнишь обо мне?",
        "Покажи мой портрет трейдера",
        "Покажи память",
        "Покажи мой портрет с учётом того, что ты обо мне знаешь",
    ]:
        assert memory.intent(q) == "portrait"
    assert memory.intent("Какие ошибки я повторяю по ETH?") == "recall"
    assert (
        memory.intent("Не запоминай, мне сложно закрывать убыточные сделки по ETH")
        == "manage"
    )
    assert memory.intent("Запомни, мне сложно закрывать сделки по ETH") == "remember"


@pytest.mark.parametrize(
    "q",
    [
        "Я не нарушаю лимит риска на сделку.",
        "Я никогда не забываю ставить стоп на ETH.",
        "Я не закрываю убыточные сделки слишком рано.",
        "Мне не сложно закрывать сделки по ETH.",
        "Мне сложно поверить, что я закрываю сделки по ETH слишком рано.",
        "Мне сложно закрывать сделки по ETH?",
        "Если мне сложно закрывать сделки по ETH, это ошибка?",
        "Мне сложно закрывать сделки по ETH. Не сохраняй это.",
        "Мой друг говорит, что мне сложно закрывать сделки по ETH.",
        "А правда ли мне сложно закрывать сделки по ETH",
        "Я сегодня слишком рано закрыл сделку по ETH.",
        "Раньше мне было сложно закрывать позиции по ETH.",
        "Я слишком поздно пришёл, пока смотрел BTC.",
    ],
)
def test_portrait_empty_model_selection_does_not_promote_probable_or_negative_claims(q):
    items = portrait.candidates(q)
    assert not portrait.classify_with_reply('{"answer":"Ок","selections":[]}', items)[1]
    assert memory.intent(q) != "remember"


@pytest.mark.parametrize("prior", [None, "journal|BTC|7|", "market|SOL|30|"])
def test_portrait_reliable_error_and_mixed_review(connect, monkeypatch, prior):
    p = store.Preferences(
        account=True, long_memory=True, external=True, watch="BTC, ETH, SOL"
    )
    with connect() as db:
        fixture_view(db)
        seed_memory_trades(db)
        eth = {
            ("trade", "eth" + k): dict(row, coin="ETH", id="eth" + k)
            for (_, k), row in memory_trade_records(1).items()
        }
        broker.write_records(db, 101, eth)
        store.save(db, 101, p)
        if prior:
            db.execute(
                """INSERT INTO advisor_turns(uid,request_id,origin,question,answer,kind,finished_at)
             VALUES(101,'old','web','Прошлый вопрос','Ответ',%s,now())""",
                (prior,),
            )
    monkeypatch.setenv("OPENAI_API_KEY", "offline")
    calls = []

    def reply(url, **kwargs):
        packet = json.loads(kwargs["json"]["input"])
        calls.append(packet)
        text = "Проверил историю сделок."
        if "candidate_clauses" in packet:
            text = json.dumps(dict(answer=text, selections=[]))
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: dict(
                status="completed",
                output=[
                    dict(type="message", content=[dict(type="output_text", text=text)])
                ],
            ),
        )

    monkeypatch.setattr(dialogue.requests, "post", reply)
    q = ETH_DIFFICULTY + ". А как прошла неделя по ETH?"
    assert "Добавил в портрет ошибку" in memory_ask(connect, q)
    assert "Результат закрытых позиций" in calls[0]["verified"]
    assert "ETH" in calls[0]["verified"]
    assert "Добавил" not in memory_ask(connect, q, origin="voice")
    with connect() as db:
        entries = memory.snapshot(db, 101, p)["items"]
        assert [(x["kind"], x["body"]) for x in entries] == [
            ("mistake", ETH_DIFFICULTY)
        ]
        store.clear(db, 101)
    assert ETH_DIFFICULTY in memory_ask(connect, "Какие ошибки я повторяю по ETH?")
    memory_ask(connect, "Запомни, я часто захожу повторно после убытка на BTC")
    with connect() as db:
        store.clear(db, 101)
    result = memory_ask(connect, BTC_REVIEW, origin="telegram")
    assert "Проверил историю сделок" in result and "Твой портрет трейдера" not in result
    packet = calls[-1]
    assert packet["question"] == BTC_REVIEW and not packet["past"]
    assert "BTC" in packet["verified"] and "Закрыто 6" in packet["verified"]
    assert "захожу повторно" in str(packet["long_term"])
    assert ETH_DIFFICULTY not in str(packet["long_term"])
    with connect() as db:
        assert store.recent(db, 101, 1)[0]["kind"] == "journal|BTC|7|"
        store.clear(db, 101)
    memory_ask(
        connect,
        "Разбери мои сделки по ETH за неделю с учётом того, что ты обо мне помнишь",
    )
    assert calls[-1]["long_term"]["user_statements"] == [
        dict(type="mistake", text=ETH_DIFFICULTY)
    ]


def test_portrait_capacity_and_empty_history(connect):
    p = store.Preferences(long_memory=True, account=True)
    with connect() as db:
        fixture_view(db)
        store.save(db, 101, p)
        db.execute(
            "UPDATE advisor_accounts SET history_at=now(),history_from=now()-interval '32 days'"
        )
        statements = [
            portrait.Candidate(f"Мне сложно соблюдать риск {i}", "mistake")
            for i in range(25)
        ]
        assert len(memory.save_extracted(db, 101, statements)) == 15
        assert not memory.save_extracted(db, 101, statements)
    assert "Запомнил" in memory_ask(connect, "Запомни, я обычно торгую вечером")
    response = memory_ask(connect, "Покажи портрет")
    assert "нет закрытых позиций" in response and "Все записи доступны" in response
    with connect() as db:
        db.execute("UPDATE advisor_accounts SET history_error=true")
    assert "неполная" in memory_ask(connect, "Портрет трейдера")


def test_portrait_cannot_restore_after_deletion_or_disabled_memory(connect):
    q = "Мне сложно удерживать прибыльные сделки."
    with connect() as db:
        store.save(db, 101, store.Preferences())
    memory_ask(connect, q)
    with connect() as db:
        assert not db.execute("SELECT 1 FROM advisor_memories").fetchone()
        p = store.Preferences(long_memory=True)
        store.save(db, 101, p)
        store.enqueue(db, 101, q, "queued", "telegram")
        memory.erase(db, 101)
        job = store.claim(db)
    dialogue.respond(connect, job)
    with connect() as db:
        assert not memory.snapshot(db, 101, p)["items"]
        store.enqueue(db, 101, q, "other", "web")
        job = store.claim(db)
        store.clear(db, 101)
    dialogue.respond(connect, job)
    with connect() as db:
        assert not memory.snapshot(db, 101, p)["items"]


def test_signal_owner_and_profile(connect):
    with connect() as db:
        store.save(db, 8, store.Preferences(note="заметка"))
        tid = db.execute(
            "INSERT INTO signals(symbol,side,confidence,entry) VALUES('BTC_USDT','LONG',0.9,40) RETURNING id"
        ).fetchone()[0]
        db.execute(
            "INSERT INTO user_signal_access(telegram_user_id,signal_id) VALUES (8,%s)",
            (tid,),
        )
        assert not views.signal(db, 9, tid)
        store.save(db, 9, store.Preferences())
        db.execute(
            "INSERT INTO subscriptions(telegram_user_id,paid_until) VALUES(9,now()+interval '1 day')"
        )
        assert views.signal(db, 9, tid)["entry"] == 40
        db.execute("UPDATE signals SET source='personal_scanner' WHERE id=%s", (tid,))
        assert not views.signal(db, 9, tid)
        assert views.signal(db, 8, tid)["entry"] == 40
        assert not views.signal(db, 8)
        db.execute(
            "INSERT INTO signal_lifecycle(signal_id,status,entry_expires_at) VALUES(%s,'active',now()+interval '1 day')",
            (tid,),
        )
        assert views.signal(db, 8)["id"] == tid
        db.execute("UPDATE signal_lifecycle SET status='stopped' WHERE signal_id=%s", (tid,))
        assert not views.signal(db, 8)
        assert views.signal(db, 8, tid)["status"] == "stopped"
        p, _ = store.profile(db, 8)
        assert "заметка" in dialogue.evidence(
            "profile", views.dashboard(db, 8, p), p, None
        )


def test_stress_and_limits(position, order):
    p = store.Preferences(total=1.5)
    a = risk.portfolio(dict(balance=1000), [position], [order])
    data = {"portfolio": a, "active": True, "account_at": 10, "alert": {}}
    assert "-10.10" in dialogue.stress_text(data, p, "Что если BTC упадёт на 5%?")
    assert "превышен" in dialogue.stress_text(data, p, "Что если добавить риск 1%?")
    assert dialogue.classify("Что ты обо мне помнишь?")[0] == "profile"
    assert dialogue.classify("Почему я теряю деньги?")[0] == "journal"
    unknown = risk.portfolio(
        dict(balance=1000), [position], [dict(order, stopPrice=72)]
    )
    assert unknown["risk_pct"] is None
    assert "неизвестен" in dialogue.stress_text(
        dict(data, portfolio=unknown), p, "Что если добавить риск 1%?"
    )
