import pytest

from miniapp.signal_preferences import PILOT_SYMBOLS, SIDES, scan_union
from test_group_rollout import NOW, raw_plan, snapshot
from trading import active_plan, btc_breakdown, group_plan, scanner


BTC, ETH, SOL = PILOT_SYMBOLS
OPTIONS = {"deposit": 300, "risk_pct": 2, "lev": 10, "margin": "cross"}


@pytest.fixture(autouse=True)
def cached_test_market(monkeypatch):
    for base in ("BTC", "ETH", "SOL"):
        monkeypatch.delenv(f"BINGX_{base}_SIGNAL_MODE", raising=False)
    monkeypatch.delenv(btc_breakdown.ENABLE_ENV, raising=False)
    monkeypatch.setattr(group_plan, "history", lambda *_args: [])
    monkeypatch.setattr(group_plan.time, "time", lambda: NOW)
    monkeypatch.setattr(scanner.snap, "cached_futures_all_tickers",
                        lambda: pytest.fail("Directional scan must not preload all tickers"))


@pytest.mark.parametrize("symbol", PILOT_SYMBOLS)
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("journal", [False, True])
def test_requested_side_reuses_unmodified_plan_levels_and_checks(monkeypatch, symbol, side, journal):
    data = snapshot(symbol)
    if side == "short":
        data["ticker"]["data"]["lastPrice"] = 101
    considered = []

    def one_valid(pair, direction, *_args, **_kwargs):
        considered.append(direction)
        if direction != side:
            return {"status": "no_setup", "reason": "test_other_direction"}
        chosen = raw_plan(pair, direction)
        if journal:
            chosen.update(family="journal_structure_range", profile_version="test-journal",
                          criteria=["test"], criteria_score=.8)
        return chosen

    monkeypatch.setattr(group_plan, "candidate", one_valid)
    baseline = active_plan.make_plan(data, **OPTIONS, now=NOW, market_checks=False)
    assert baseline["primary"]["side"] == side
    assert considered == ["long", "short"]
    considered.clear()
    scoped = active_plan.make_requested_scan_plan(data, **OPTIONS, now=NOW, requested_side=side)
    assert considered == [side]
    assert scoped == baseline


def test_opposite_requests_produce_two_independent_plans_from_one_snapshot(monkeypatch):
    snapshots, called = [], []

    def quote(symbol):
        snapshots.append(symbol)
        return snapshot(symbol)

    def both(symbol, side, *_args, **_kwargs):
        called.append((symbol, side))
        candidate = raw_plan(symbol, side)
        if side == "short":
            candidate.update(entry=98., stop=103., tp1=90., tp2=86.)
        return candidate

    monkeypatch.setattr(scanner.snap, "build_group_snapshot", quote)
    monkeypatch.setattr(group_plan, "candidate", both)
    sides = {BTC: SIDES, "DOT_USDT": SIDES}
    plans = scanner.scan_all([BTC, "BTC-USDT", ETH, "DOT_USDT"], directions=sides, **OPTIONS, workers=1)
    assert snapshots == [BTC]
    assert called == [(BTC, "long"), (BTC, "short")]
    assert [p["primary"]["side"] for p in plans] == ["long", "short"]
    assert len({p["strategy"]["decision_key"] for p in plans}) == 2


def test_short_only_profile_rejects_long_before_requesting_a_quote(monkeypatch):
    monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, active_plan.BTC_BREAKDOWN_ONLY)
    monkeypatch.setattr(scanner.snap, "build_group_snapshot", lambda _: pytest.fail("No eligible direction"))
    answers = scanner.scan_all([BTC], directions={BTC: ("long",)}, **OPTIONS, workers=1)
    assert len(answers) == 1 and answers[0]["reasons"] == ["group_no_setup:direction_not_enabled"]


def test_requested_short_uses_the_existing_short_profile_without_legacy_long(monkeypatch):
    monkeypatch.setenv(active_plan.BTC_SIGNAL_MODE_ENV, active_plan.BTC_BREAKDOWN_ONLY)
    monkeypatch.setattr(active_plan.directional_group_scan, "make_plan",
                        lambda *_a, **_k: pytest.fail("No fallback from the configured short profile"))
    seen = []

    def breakdown(_market, *_args, **kwargs):
        seen.append(kwargs)
        return {"primary": {"side": "short"}}

    monkeypatch.setattr(active_plan.btc_breakdown_plan, "make_plan", breakdown)
    plan = active_plan.make_requested_scan_plan(snapshot(BTC), **OPTIONS, requested_side="short")
    assert plan["primary"]["side"] == "short"
    assert len(seen) == 1
    assert seen[0]["market_checks"] is False and seen[0]["allow_legacy_long"] is False


def test_pilot_rate_limit_stops_further_symbol_fetches(monkeypatch):
    seen = []

    def limited(symbol):
        seen.append(symbol)
        raise scanner.snap.BingxAPIError("rate limited", code=100410)

    monkeypatch.setattr(scanner.snap, "build_group_snapshot", limited)
    plans = scanner.scan_all([BTC, ETH], directions={BTC: ("long",), ETH: ("short",)}, **OPTIONS, workers=1)
    assert seen == [BTC]
    assert len(plans) == 2 and all(p["error_code"] == 100410 for p in plans)


def test_union_preserves_legacy_defaults_respects_pause_and_ignores_invalid_rows():
    assert scan_union([(None, None)]) == dict.fromkeys(PILOT_SYMBOLS, SIDES)
    assert scan_union([
        ({"long": [], "short": []}, None),
        ({"long": [BTC], "short": []}, None),
        ({"long": [], "short": [SOL]}, None),
        ({"long": [], "short": [SOL]}, None),
        ({"long": ["DOT_USDT"], "short": []}, None),
        (None, ["ungrouped"]),
    ]) == {BTC: ("long",), SOL: ("short",)}
