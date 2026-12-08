"""Scanner adapter for one requested side of the frozen group strategy.

Use the original candidate, contract sizing and publication checks. The
frozen group adapter stays byte-for-byte unchanged for historical replay and
for the default two-direction /plan path.
"""
import logging
import time

from evaluation.sector_data import FOUR_HOURS, digest
from miniapp.signal_preferences import PILOT_SYMBOLS, SIDES
from miniapp.signal_markets import pair_symbol
from trading import group_plan as group
from trading.trade_plan import last_price_from_snapshot, normalize_for_contract, plan_payload_errors


logger = logging.getLogger(__name__)


def make_plan(snapshot, side, deposit, risk_pct, lev, margin, *, now=None):
    realtime = now is None
    now = int(time.time()) if realtime else int(now)
    symbol = pair_symbol(snapshot.get("symbol"))
    catalog = group.registry()
    definitions, mapping, passports = group.catalog()
    group_id = mapping.get(symbol)
    strategy = {
        "version": group.VERSION, "group": group_id, "experimental": True, "entry_type": "stop",
        "catalog_version": catalog["version"], "catalog_sha256": catalog["sha256"],
        "timeframes": ["4h", "1d"], "definitions_sha256": digest(definitions),
        "group_rules_sha256": digest(group.load_rules()), "confidence_is_probability": False,
        "profitability_validated": False, "economic_admission": "not_independently_verified",
        "funding_supply_incident_gold_reference_verified": False,
    }

    def skip(reason, **details):
        return {"symbol": symbol, "side": "skip", "confidence": 0., "reasons": [reason],
                "used_cache": bool(snapshot.get("stale")), "strategy": dict(strategy), **details}

    if symbol not in PILOT_SYMBOLS or side not in SIDES:
        return skip("outside_directional_pilot")
    if not group_id:
        return skip("unclassified_symbol_no_group_fallback")
    if snapshot.get("stale") or snapshot.get("fallback", {}).get("used_cache"):
        return skip("stale_market_data")
    if snapshot.get("exchange", "bingx") != "bingx":
        return skip("wrong_exchange")
    try:
        for setting in (deposit, risk_pct, lev):
            group._finite(setting)
        if not -5 <= now - int(snapshot["ts"]) / 1000 <= 600:
            return skip("stale_market_data")
        detail = snapshot["contract"]
        if detail.get("symbol") != symbol or detail.get("active") is not True:
            return skip("active_matching_contract_required")
        tick = group._finite(detail["priceUnit"])
        current = group._finite(last_price_from_snapshot(snapshot))
        as_of = now // FOUR_HOURS * FOUR_HOURS
        market = {symbol: group.history(symbol, as_of, snapshot)}
        passport = passports.get(symbol)
        benchmarks = ["BTC_USDT"] if definitions["groups"][group_id]["btc"] != "none" else []
        if passport and passport.get("additional_benchmark"):
            benchmarks.append(passport["additional_benchmark"])
        for benchmark in benchmarks:
            if benchmark not in market:
                market[benchmark] = group.history(benchmark, as_of)
        raw = group.candidate(symbol, side, market, as_of=as_of, tick=tick,
                              passport=passport, _feature_cache={})
        if raw["status"] != "technical_candidate_not_admitted":
            prefix = "group_data_unavailable:" if raw["status"] == "blocked_data" else "group_no_setup:"
            reason = raw.get("reason", "no_group_setup")
            return skip(prefix + reason, direction_decisions=[{"side": side, "status": raw["status"], "reason": reason}])
        if raw["side"] != side:
            return skip("requested_direction_mismatch")
        normalized = normalize_for_contract(snapshot, side, raw["entry"], raw["stop"], raw["tp1"], raw["tp2"],
                                            deposit, risk_pct, lev)
        if normalized["errors"]:
            return skip("group_sizing:" + "/".join(normalized["errors"]))
        if any(normalized[key] != raw[key] for key in ("entry", "stop", "tp1", "tp2")):
            return skip("group_contract_rounding_changed_levels")
        ticker = snapshot.get("ticker", {}).get("data", {})
        if isinstance(ticker, list):
            ticker = ticker[0] if len(ticker) == 1 else {}
        if group._finite(ticker.get("quoteVolume", ticker.get("amount24", 0))) < (5_000_000 if group_id == "meme" else 1_000_000):
            return skip("group_liquidity_turnover")
        fee = group._finite(detail.get("raw", {}).get("takerFeeRate"), positive=False)
        if fee > .01:
            return skip("invalid_contract_fee")
        delivered_at = int(time.time()) if realtime else now
        sign = 1 if side == "long" else -1
        if (sign * (current - raw["entry"]) >= 0 or sign * (current - raw["stop"]) <= 0
                or not 0 <= delivered_at - raw["signal_time"] < raw["entry_expiry_seconds"]):
            return skip("group_trigger_already_used_or_invalidated")
        family = raw["family"]
        if family.startswith("journal_"):
            strategy.update(version=raw["profile_version"], mode="journal_idea", criteria=raw["criteria"])
        strategy.update(family=family, signal_time=as_of, entry_expires_at=as_of + raw["entry_expiry_seconds"],
                        max_holding_seconds=raw["max_holding_seconds"], decision_key=raw["decision_key"],
                        execution_checks={"public_taker_fee": fee, "scanner_precheck_only": True},
                        verified_at=delivered_at)
        daily = raw["daily_regime"]
        regime = "range" if family in ("R", "structure_range", "journal_structure_range") else "trend"
        primary = dict(normalized, side=side, confidence=raw.get("criteria_score", 1.),
                       entry_type="stop", entry_expiry_bars=2,
                       max_holding_bars=raw["max_holding_seconds"] // FOUR_HOURS,
                       entry_expiry_seconds=strategy["entry_expires_at"] - delivered_at,
                       max_holding_seconds=raw["max_holding_seconds"],
                       tps=[{"price": raw["tp1"], "pct": .5}, {"price": raw["tp2"], "pct": .5}],
                       reasons=["trend_1d=" + daily, "regime=" + regime])
        plan = {"symbol": symbol, "price": current, "primary": primary, "alternate": None,
                "trend": {"1d": daily, "regime": regime}, "used_cache": False,
                "strategy": strategy, "lev": lev, "margin": margin}
        errors = plan_payload_errors(plan)
        return skip("invalid_group_plan:" + "/".join(errors)) if errors else plan
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
        reason = str(exc)
        return skip(reason if reason in group.MARKET_FILTER_REASONS else "group_data_rejected:" + reason[:160])
    except Exception as exc:
        logger.warning("directional group market unavailable symbol=%s side=%s error=%s",
                       symbol, side, type(exc).__name__)
        return skip("group_market_unavailable", error_type=type(exc).__name__, error_code=getattr(exc, "code", None))
