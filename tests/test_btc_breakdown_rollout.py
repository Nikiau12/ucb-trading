import asyncio
from copy import deepcopy

import pytest

from evaluation.sector_data import FOUR_HOURS
from evaluation.sector_entries import features
from trading import active_plan, btc_breakdown, group_plan as group, state
from trading.analytics.structure import Bar


H = FOUR_HOURS
AS_OF = (120000+1)*H
NOW = AS_OF+5*60


def closed_bars(*, rising=False, wick=False):
    n = 130*6
    start = AS_OF-(n+1)*H
    shift = .01 if rising else -.01
    history = [Bar(start+i*H,p,p+.4,p-.4,p,1.) for i in range(n) for p in (150+i*shift,)]
    p = history[-1].c
    return [*history,Bar(AS_OF-H,p,p+.2,p-2.2,p-.10 if wick else p-1.8,1.)]


def snapshot(symbol=btc_breakdown.SYMBOL):
    price = closed_bars()[-1].c
    return {"symbol":symbol,"exchange":"bingx","ts":NOW*1000,
            "contract":{"symbol":symbol,"active":True,"priceUnit":.01,"contractSize":1,
                        "volUnit":.001,"minVol":.001,"maxLeverage":5,"raw":{"takerFeeRate":.0005}},
            "ticker":{"data":{"lastPrice":price,"quoteVolume":20_000_000}},
            "stale":False}


@pytest.fixture
def engine(monkeypatch):
    bars = closed_bars()
    px = bars[-1].c
    public = PublicFixture(px)
    clock = [NOW]
    monkeypatch.delenv(active_plan.BTC_SIGNAL_MODE_ENV, raising=False)
    monkeypatch.setenv(btc_breakdown.ENABLE_ENV,btc_breakdown.VERSION)
    monkeypatch.setattr(group.time,"time",lambda:clock[0])
    monkeypatch.setattr(group,"_public",lambda:public)
    monkeypatch.setattr(group,"history",lambda *_:bars)
    monkeypatch.setattr(group,"candidate",lambda _s,side,*_a,**_k:
                        {"status":"no_setup","reason":"price_confirmation"} if side=="long"
                        else pytest.fail("No legacy short fallback in opt-in mode"))
    return public,clock


class PublicFixture:
    def __init__(self,price):
        self.price = price
        self.touch = None
        self.calls = []

    def futures_ticker(self,symbol):
        self.calls.append(("ticker",symbol))
        return snapshot(symbol)["ticker"]

    def http_get(self,path,params):
        self.calls.append((path,params))
        assert path=="/openApi/swap/v2/quote/depth"
        return {"code":0,"data":{"T":NOW*1000,"bidsCoin":[[self.price-.01,10_000]],
                                  "asksCoin":[[self.price+.01,10_000]]}}

    def futures_kline(self,symbol,interval,limit):
        self.calls.append((symbol,interval,limit))
        assert symbol=="BTC_USDT" and interval=="1m"
        rows = [{"time":t,"open":self.price,"high":self.price+.05,"low":self.price-.05,
                 "close":self.price,"volume":1} for t in range(AS_OF,NOW+1,60)]
        if self.touch is not None:
            rows[1]["low"] = self.touch
        return {"data":rows}


def make(rows):
    return btc_breakdown.candidate("BTC_USDT",{"BTC_USDT":rows},as_of=AS_OF,tick=.01,feature_cache={})


def test_closed_candle_short_ignores_new_forming_bar():
    bars = closed_bars()
    got = make(bars)
    forming = Bar(AS_OF,100.,1000.,1.,1000.,1.)
    assert got == make([*bars,forming])
    assert got["side"]=="short"
    assert got["breakdown_context"]["daily_closed_at"]==AS_OF-H
    assert got["entry"]==pytest.approx(bars[-1].l-.01)
    assert got["tp2"] < got["tp1"] < got["entry"] < got["stop"]
    assert got["entry_expiry_seconds"]==H


@pytest.mark.parametrize("bars,reason", [
    (closed_bars(rising=True),"daily_regime"),
    (closed_bars(wick=True),"price_confirmation"),
])
def test_no_short_on_bullish_daily_context_or_wick_only(bars,reason):
    assert make(bars)=={"status":"no_setup","reason":reason}


def test_gapped_and_unclosed_history_do_not_create_signal():
    bars=closed_bars()
    assert make([*bars[:-5],*bars[-4:]])["status"]=="blocked_data"
    assert make(bars[:-1])["status"]=="blocked_data"


def test_no_repeated_downside_signal_in_the_six_bar_watch():
    bars=closed_bars()
    bars += [Bar(AS_OF,140.,140.2,133.,134.,1.)]
    out=list(btc_breakdown.breakdowns(features(bars,AS_OF+H)))
    assert [b.as_of for b in out if b.as_of>=AS_OF]==[AS_OF]


def test_price_tick_is_subtracted_once():
    event=btc_breakdown.Breakdown(AS_OF,100.,99.1,99.4,2.,AS_OF-H,110.,120.)
    assert btc_breakdown.levels(event,.1)["entry"]==99.


def test_setting_is_explicit_and_other_markets_are_unaffected(monkeypatch):
    monkeypatch.setattr(group,"make_plan",lambda _snapshot,*_,**_options:"legacy")
    monkeypatch.setattr(active_plan.btc_breakdown_plan,"make_plan",lambda _snapshot,*_,**_options:"opt-in")
    monkeypatch.setattr(active_plan,"_l1_plan",lambda _snapshot,pair,*_,**_kwargs:pair)
    monkeypatch.delenv(active_plan.BTC_SIGNAL_MODE_ENV, raising=False)
    monkeypatch.delenv(btc_breakdown.ENABLE_ENV,raising=False)
    assert active_plan.btc_signal_profile() == "legacy-group"
    assert active_plan.make_plan(snapshot(),300,2,10,"cross")=="legacy"
    monkeypatch.setenv(btc_breakdown.ENABLE_ENV,"true")
    assert active_plan.make_plan(snapshot(),300,2,10,"cross")=="legacy"
    monkeypatch.setenv(btc_breakdown.ENABLE_ENV,btc_breakdown.VERSION)
    assert active_plan.make_plan(snapshot(),300,2,10,"cross")=="opt-in"
    monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, active_plan.BTC_BREAKDOWN_ONLY)
    assert active_plan.btc_signal_profile() == f"{btc_breakdown.VERSION}:breakdown-only"
    assert active_plan.make_plan(snapshot(),300,2,10,"cross")=="opt-in"
    for pair in ("ETH_USDT","SOL_USDT"):
        assert active_plan.make_plan(snapshot(pair),300,2,10,"cross")=="legacy"
    for pair in ("DOT_USDT","SUI_USDT"):
        assert active_plan.make_plan(snapshot(pair),300,2,10,"cross")==pair


def breakdown_only(monkeypatch):
    monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, active_plan.BTC_BREAKDOWN_ONLY)
    monkeypatch.delenv(btc_breakdown.ENABLE_ENV, raising=False)
    monkeypatch.setattr(group, "candidate", lambda *_a, **_k: pytest.fail("Legacy candidate evaluated"))
    monkeypatch.setattr(group, "make_plan", lambda *_a, **_k: pytest.fail("Legacy plan fallback"))


@pytest.mark.parametrize("rows,reason", [
    (closed_bars(rising=True), "group_no_setup:daily_regime"),
    (closed_bars(wick=True), "group_no_setup:price_confirmation"),
    (closed_bars()[:-1], "group_data_unavailable:"),
])
def test_breakdown_only_never_falls_back_after_rejection(engine, monkeypatch, rows, reason):
    from trading.group_labels import group_decision_explanation

    breakdown_only(monkeypatch)
    plan = active_plan.make_plan(snapshot(), 300, 2, 10, "cross", now=NOW,
                                 markets={"BTC_USDT": rows})
    assert plan["side"] == "skip" and plan["reasons"][0].startswith(reason)
    assert "primary" not in plan and plan["strategy"]["version"] == btc_breakdown.VERSION
    assert "этот профиль BTC выдаёт только шорты" in group_decision_explanation(plan, "ru")


@pytest.mark.parametrize("strategy", [None, {"version": group.VERSION}])
@pytest.mark.parametrize("side", ["long", "short"])
def test_breakdown_only_rejects_legacy_btc_drafts_at_publication(monkeypatch, strategy, side):
    breakdown_only(monkeypatch)
    monkeypatch.setattr(group, "prepare_for_publication", lambda plan: plan)
    old = {"symbol": "btc-usdt", "strategy": strategy, "primary": {"side": side}}
    assert active_plan.prepare_for_publication(old) is None
    eth = {**old, "symbol": "ETH_USDT"}
    assert active_plan.prepare_for_publication(eth) is eth


def test_invalid_replacement_mode_does_not_restore_legacy_btc(engine, monkeypatch):
    provisional = active_plan.make_plan(snapshot(), 300, 2, 10, "cross", market_checks=False)
    monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, "breakdown-typo")
    plan = active_plan.make_plan(snapshot(), 300, 2, 10, "cross")
    assert plan["reasons"] == ["btc_signal_mode_invalid"]
    assert active_plan.prepare_for_publication(provisional) is None
    assert active_plan.prepare_for_publication({"symbol": "BTC_USDT"}) is None


def test_candidate_does_not_override_existing_long_proposal(engine,monkeypatch):
    from test_group_rollout import raw_plan

    def legacy(symbol,side,*_a,**_k):
        if side=="long":
            return {**raw_plan(symbol),"signal_time":AS_OF,"entry":150.,"stop":135.,
                    "tp1":170.,"tp2":182.,"risk_price":15.}
        return {"status":"no_setup","reason":"price_confirmation"}

    monkeypatch.setattr(group,"candidate",legacy)
    monkeypatch.setattr(btc_breakdown,"candidate",lambda *_a,**_k:pytest.fail("A valid long has priority"))
    found=active_plan.make_plan(snapshot(),300,2,10,"cross",market_checks=False)
    assert found["primary"]["side"]=="long"
    assert found["strategy"]["version"]==group.VERSION


def test_final_publication_rejects_chased_used_expired_or_disabled_plan(engine,monkeypatch):
    public, clock=engine
    plan=active_plan.make_plan(snapshot(),300,2,10,"cross",market_checks=False)
    assert plan["strategy"]["version"]==btc_breakdown.VERSION
    assert plan["strategy"]["entry_expires_at"]==AS_OF+H
    assert len(public.calls)==0
    assert active_plan.prepare_for_publication(plan)["strategy"]["verified_at"]==NOW
    assert state._signal_lifecycle_durations(plan)==(AS_OF+H-NOW,96*3600)
    public.touch=plan["primary"]["entry"]
    assert active_plan.prepare_for_publication(plan) is None
    call_count=len(public.calls)
    clock[0]=AS_OF+H
    assert active_plan.prepare_for_publication(plan) is None and len(public.calls)==call_count
    clock[0]=NOW
    monkeypatch.delenv(btc_breakdown.ENABLE_ENV)
    assert active_plan.prepare_for_publication(plan) is None and len(public.calls)==call_count


def test_new_personal_long_mode_preserves_valid_breakdown_short(engine, monkeypatch):
    breakdown_only(monkeypatch)
    legacy = active_plan.make_plan(snapshot(), 300, 2, 10, "cross", now=NOW, market_checks=False)
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, active_plan.BTC_BREAKDOWN_WITH_PERSONAL_LONG)
    assert legacy["primary"]["side"] == "short"
    assert active_plan.make_plan(snapshot(), 300, 2, 10, "cross", now=NOW, market_checks=False) == legacy
    assert active_plan.make_requested_scan_plan(snapshot(), 300, 2, 10, "cross",
                                                requested_side="short", now=NOW) == legacy
    assert active_plan.prepare_for_publication(legacy, source="scanner") is not None


def configure_manual_bot(bot, monkeypatch):
    async def allowed(_):
        return "paid"

    monkeypatch.setattr(bot,"require_deposit",allowed)
    monkeypatch.setattr(bot,"gate_access",allowed)
    monkeypatch.setattr(bot,"is_admin",lambda *_:False)
    monkeypatch.setattr(bot,"get_lang",lambda *_:"ru")
    monkeypatch.setattr(bot.st,"user_accepts_symbol",lambda *_:True)
    monkeypatch.setattr(bot.st,"get_user_settings",lambda *_:{"deposit":300,"risk_pct":2,"lev":10,"margin":"cross"})
    monkeypatch.setattr(bot.snap,"build_group_snapshot",snapshot)


@pytest.mark.parametrize("replacement", [False, True])
def test_scanner_and_plan_persist_one_profile_and_same_levels(engine, monkeypatch, replacement):
    from test_user_journey_e2e import FakeMessage,bot

    if replacement:
        breakdown_only(monkeypatch)
    configure_manual_bot(bot, monkeypatch)
    scan=bot.sc.scan_symbol("BTC-USDT",300,2,10,"cross")
    saved=[]
    monkeypatch.setattr(bot.st,"save_signal",lambda plan,*_a,**_k:saved.append(deepcopy(plan)) or 777)
    monkeypatch.setattr(bot.st,"grant_signal_access",lambda *_:None)
    monkeypatch.setattr(bot,"debit_trial",lambda *_:None)
    message=FakeMessage("/plan BTC_USDT")
    asyncio.run(bot.cmd_plan(message))
    assert len(saved)==1, [reply.text for reply in message.replies]
    assert saved[0]["strategy"]["decision_key"]==scan["strategy"]["decision_key"]
    assert saved[0]["primary"]["entry"]==scan["primary"]["entry"]
    assert saved[0]["primary"]["tps"]==scan["primary"]["tps"]
    assert saved[0]["strategy"]["historical_next_open_result_applies"] is False
    assert "Экспериментальная стратегия" in message.replies[0].text and "#777" in message.replies[0].text


def test_manual_handlers_do_not_show_a_rejected_legacy_draft(monkeypatch):
    from test_user_journey_e2e import FakeMessage, _actionable_plan, bot

    breakdown_only(monkeypatch)
    configure_manual_bot(bot, monkeypatch)
    old = _actionable_plan()
    monkeypatch.setattr(active_plan, "make_plan", lambda *_a, **_k: old)
    monkeypatch.setattr(bot.st, "save_signal", lambda *_a, **_k: pytest.fail("Legacy draft saved"))
    monkeypatch.setattr(bot, "debit_trial", lambda *_a: pytest.fail("Rejected draft consumed trial"))
    message = FakeMessage("/plan BTC_USDT")
    asyncio.run(bot.cmd_plan(message))
    assert message.replies[0].edits
    assert "TP1" not in message.replies[0].edits[-1]
    scan_message = FakeMessage("/scan")
    assert asyncio.run(bot._send_plan_and_record(scan_message, old, 300, 2, "ru")) is False
    assert not scan_message.replies
