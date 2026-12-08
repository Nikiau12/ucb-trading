"""Route new signals to explicit per-market profiles without changing research.

BTC, ETH and SOL default to the existing group adapter. BTC can instead use
breakdown shorts, with an explicit option to allow group longs in personal scans.
DOT and SUI use the frozen L1 signal rule. The usual BingX publication and
sizing checks still apply.
"""
from __future__ import annotations

import logging
import os
import time

from evaluation import sector_entries as entries
from evaluation.sector_data import FOUR_HOURS, digest
from miniapp.signal_markets import GROUP_RULES, L1_TWO_CLOSE, PERSONAL_SCANNER_SOURCE, pair_symbol, profile_for
from miniapp.signal_preferences import PILOT_SYMBOLS, SIDES, enabled as personal_scan_enabled
from trading import btc_breakdown, btc_breakdown_plan, directional_group_scan, group_plan, l1_two_close
from trading.group_journal_ideas import VERSION as JOURNAL_VERSION
from trading.trade_plan import last_price_from_snapshot, normalize_for_contract, plan_payload_errors


VERSION = "bingx-five-markets-v1"
L1_VERSION = "l1-bingx-two-close-v1"
BTC_SIGNAL_MODE_ENV = "BINGX_BTC_SIGNAL_MODE"
BTC_BREAKDOWN_ONLY = "breakdown-only"
BTC_BREAKDOWN_WITH_PERSONAL_LONG = "breakdown-with-personal-long"
_BTC_BREAKDOWN_MODES = (BTC_BREAKDOWN_ONLY, BTC_BREAKDOWN_WITH_PERSONAL_LONG)
logger = logging.getLogger(__name__)


def _btc_breakdown_enabled():
    return os.environ.get(btc_breakdown.ENABLE_ENV) == btc_breakdown.VERSION


def _btc_signal_mode(symbol):
    return os.environ.get(BTC_SIGNAL_MODE_ENV, "") if symbol == btc_breakdown.SYMBOL else ""


def _btc_personal_long_enabled(mode):
    return mode == BTC_BREAKDOWN_WITH_PERSONAL_LONG and personal_scan_enabled()


def requires_saved_signal(plan):
    """Do not show an untracked trade, even for a legacy BTC draft with no tags."""
    return bool(plan.get("strategy") or _btc_signal_mode(pair_symbol(plan.get("symbol"))))


def btc_signal_profile():
    """Report the startup profile without exposing environment values."""
    mode = _btc_signal_mode(btc_breakdown.SYMBOL)
    if mode:
        if mode not in _BTC_BREAKDOWN_MODES:
            return "blocked-invalid-mode"
        active_mode = BTC_BREAKDOWN_WITH_PERSONAL_LONG if _btc_personal_long_enabled(mode) else BTC_BREAKDOWN_ONLY
        return f"{btc_breakdown.VERSION}:{active_mode}"
    return f"{btc_breakdown.VERSION}:legacy-long" if _btc_breakdown_enabled() else "legacy-group"


def _skip(symbol, reason, strategy=None, **details):
    result = {"symbol": symbol, "side": "skip", "confidence": 0., "reasons": [reason], **details}
    if strategy is not None:
        result["strategy"] = strategy
    return result


def _l1_plan(snapshot, symbol, deposit, risk_pct, lev, margin, *, now, markets, market_checks):
    realtime = now is None
    now = int(time.time()) if realtime else int(now)
    as_of = now // FOUR_HOURS * FOUR_HOURS
    strategy = {"version": L1_VERSION, "group": "l1", "family": L1_TWO_CLOSE,
                "experimental": True, "timeframes": ["4h", "1d"], "entry_type": "stop",
                "confidence_is_probability": False, "profitability_validated": False,
                "economic_admission": "not_independently_verified"}

    def skip(reason, **details):
        return _skip(symbol, reason, strategy, **details)

    finite = group_plan._finite
    try:
        if snapshot.get("stale") or (snapshot.get("fallback") or {}).get("used_cache"):
            return skip("stale_market_data", used_cache=True)
        if snapshot.get("exchange", "bingx") != "bingx":
            return skip("wrong_exchange")
        if not -5 <= now - int(snapshot["ts"]) / 1000 <= 600:
            return skip("stale_market_data")
        for value in (deposit, risk_pct, lev):
            finite(value)
        contract = snapshot["contract"]
        if contract.get("symbol") != symbol or contract.get("active") is not True:
            return skip("active_matching_contract_required")
        tick = finite(contract["priceUnit"])
        current = finite(last_price_from_snapshot(snapshot))

        def features(pair):
            rows = (markets or {}).get(pair)
            if rows is None:
                rows = group_plan.history(pair, as_of, snapshot if pair == symbol else None)
            # Identical input window to the comparison; exclude forming bars.
            closed = [bar for bar in rows if bar.ts + FOUR_HOURS <= as_of][-l1_two_close.HISTORY_4H:]
            return entries.features(closed, as_of)

        own, btc = features(symbol), features("BTC_USDT")
        proposal = l1_two_close.candidate(as_of, own, btc, tick)
        if proposal is None:
            return skip("group_no_setup:price_confirmation", direction_decisions=[
                {"side": side, "status": "no_setup", "reason": "price_confirmation"}
                for side in ("long", "short")
            ])
        raw = {**proposal, "symbol": symbol, "group": "l1"}
        normalized = normalize_for_contract(snapshot, raw["side"], raw["entry"], raw["stop"],
                                            raw["tp1"], raw["tp2"], deposit, risk_pct, lev)
        if normalized["errors"]:
            return skip("group_sizing:" + "/".join(normalized["errors"]))
        if any(normalized[key] != raw[key] for key in ("entry", "stop", "tp1", "tp2")):
            return skip("group_contract_rounding_changed_levels")
        if market_checks:
            execution = group_plan.check_execution_market(snapshot, raw, normalized, None if realtime else now)
        else:
            ticker = snapshot.get("ticker", {}).get("data", {})
            if isinstance(ticker, list):
                ticker = ticker[0] if len(ticker) == 1 else {}
            if finite(ticker.get("quoteVolume", ticker.get("amount24", 0))) < 1_000_000:
                return skip("group_liquidity_turnover")
            fee = finite(contract.get("raw", {}).get("takerFeeRate"), positive=False)
            if fee > .01:
                return skip("invalid_contract_fee")
            execution = {"public_taker_fee": fee, "scanner_precheck_only": True}

        checked_at = int(time.time()) if realtime else now
        expiry = as_of + raw["entry_expiry_seconds"]
        if market_checks:
            group_plan.check_unused_trigger(raw, checked_at, current)
        else:
            sign = 1 if raw["side"] == "long" else -1
            if (sign * (current - raw["entry"]) >= 0 or sign * (current - raw["stop"]) <= 0
                    or not as_of <= checked_at < expiry):
                return skip("group_trigger_already_used_or_invalidated")

        direction = own["regime"]
        strategy.update(signal_time=as_of, entry_expires_at=expiry, verified_at=checked_at,
                        max_holding_seconds=raw["max_holding_seconds"], execution_checks=execution,
                        decision_key=digest({"version": L1_VERSION, "symbol": symbol,
                                             "side": raw["side"], "signal_time": as_of}))
        primary = dict(normalized, side=raw["side"], confidence=1., entry_type="stop",
                       entry_expiry_bars=raw["entry_expiry_seconds"] // FOUR_HOURS,
                       entry_expiry_seconds=expiry - checked_at,
                       max_holding_bars=raw["max_holding_seconds"] // FOUR_HOURS,
                       max_holding_seconds=raw["max_holding_seconds"],
                       tps=[{"price": raw["tp1"], "pct": .5}, {"price": raw["tp2"], "pct": .5}],
                       reasons=["trend_1d=" + direction, "regime=trend"])
        plan = {"symbol": symbol, "price": current, "primary": primary, "alternate": None,
                "trend": {"1d": direction, "regime": "trend"}, "used_cache": False,
                "strategy": strategy, "lev": lev, "margin": margin}
        errors = plan_payload_errors(plan)
        return skip("invalid_group_plan:" + "/".join(errors)) if errors else plan
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
        reason = str(exc)
        return skip(reason if reason in group_plan.MARKET_FILTER_REASONS else "group_data_rejected:" + reason[:160])
    except Exception as exc:
        logger.warning("L1 market unavailable symbol=%s error=%s", symbol, type(exc).__name__)
        return skip("group_market_unavailable", error_type=type(exc).__name__, error_code=getattr(exc, "code", None))


def make_plan(snapshot, deposit, risk_pct, lev, margin, *, now=None, markets=None, market_checks=True):
    symbol = pair_symbol(snapshot.get("symbol"))
    profile = profile_for(symbol)
    options = dict(now=now, markets=markets, market_checks=market_checks)
    if profile == GROUP_RULES:
        mode = _btc_signal_mode(symbol)
        if mode in _BTC_BREAKDOWN_MODES:
            if _btc_personal_long_enabled(mode):
                options["disabled_long_reason"] = "btc_long_personal_only"
            return btc_breakdown_plan.make_plan(
                snapshot, deposit, risk_pct, lev, margin, allow_legacy_long=False, **options,
            )
        if mode:
            return _skip(symbol, "btc_signal_mode_invalid")
        if symbol == btc_breakdown.SYMBOL and _btc_breakdown_enabled():
            return btc_breakdown_plan.make_plan(snapshot, deposit, risk_pct, lev, margin, **options)
        return group_plan.make_plan(snapshot, deposit, risk_pct, lev, margin, **options)
    if profile == L1_TWO_CLOSE:
        return _l1_plan(snapshot, symbol, deposit, risk_pct, lev, margin, **options)
    return _skip(symbol, "outside_active_markets")


def requested_scan_sides(symbol, requested):
    """Intersect subscription demand with the existing market profile."""
    symbol = pair_symbol(symbol)
    if symbol not in PILOT_SYMBOLS:
        return ()
    mode = _btc_signal_mode(symbol)
    if mode in _BTC_BREAKDOWN_MODES and not _btc_personal_long_enabled(mode):
        return ("short",) if "short" in requested else ()
    if mode and mode not in _BTC_BREAKDOWN_MODES:
        return ()
    return tuple(side for side in SIDES if side in requested)


def make_requested_scan_plan(snapshot, deposit, risk_pct, lev, margin, *, requested_side, now=None):
    """Resolve one side without letting demand for the other side affect it."""
    symbol = pair_symbol(snapshot.get("symbol"))
    if requested_side not in requested_scan_sides(symbol, (requested_side,)):
        return _skip(symbol, "group_no_setup:direction_not_enabled")
    if requested_side == "short" and symbol == btc_breakdown.SYMBOL and (
        _btc_signal_mode(symbol) in _BTC_BREAKDOWN_MODES or _btc_breakdown_enabled()
    ):
        return btc_breakdown_plan.make_plan(
            snapshot, deposit, risk_pct, lev, margin, now=now, market_checks=False,
            allow_legacy_long=False,
        )
    return directional_group_scan.make_plan(snapshot, requested_side, deposit, risk_pct, lev, margin, now=now)


def prepare_for_publication(plan, *, source=None):
    symbol = pair_symbol(plan.get("symbol"))
    profile = profile_for(symbol)
    if profile not in {GROUP_RULES, L1_TWO_CLOSE}:
        return None
    strategy = plan.get("strategy") or {}
    mode = _btc_signal_mode(symbol)
    primary = plan.get("primary") or {}
    breakdown = strategy.get("version") == btc_breakdown.VERSION or strategy.get("family") == btc_breakdown.FAMILY
    personal_btc_long = (
        _btc_personal_long_enabled(mode) and source == PERSONAL_SCANNER_SOURCE
        and plan.get("requested_side") == primary.get("side") == "long"
        and strategy.get("group") == "core_btc" and strategy.get("entry_type") == "stop"
        and strategy.get("version") in (group_plan.VERSION, JOURNAL_VERSION)
    )
    if mode and (mode not in _BTC_BREAKDOWN_MODES or not (breakdown or personal_btc_long)):
        return None
    if breakdown:
        if (symbol != btc_breakdown.SYMBOL or (mode not in _BTC_BREAKDOWN_MODES and not _btc_breakdown_enabled())
                or strategy.get("version") != btc_breakdown.VERSION or strategy.get("family") != btc_breakdown.FAMILY
                or primary.get("side") != "short"):
            return None
        return btc_breakdown_plan.prepare_for_publication(plan)
    if profile == L1_TWO_CLOSE:
        if strategy.get("version") != L1_VERSION or strategy.get("family") != L1_TWO_CLOSE:
            return None
    return group_plan.prepare_for_publication(plan)
