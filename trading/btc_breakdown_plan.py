"""BTC opt-in adapter around the unchanged group runtime and lifecycle."""
import logging
import time

from evaluation.sector_data import FOUR_HOURS
from miniapp.signal_markets import pair_symbol
from trading import btc_breakdown as rule, group_plan as group
from trading.group_catalog import registry
from trading.trade_plan import last_price_from_snapshot, normalize_for_contract, plan_payload_errors


logger = logging.getLogger(__name__)


def make_plan(snapshot, deposit, risk_pct, lev, margin, *, now=None, markets=None,
              market_checks=True, allow_legacy_long=True, disabled_long_reason="btc_long_disabled"):
    """Build the new BTC short. The older opt-in can still keep legacy longs."""
    if pair_symbol(snapshot.get("symbol")) != rule.SYMBOL:
        return {"symbol":rule.SYMBOL,"side":"skip","confidence":0.,"reasons":["active_matching_contract_required"]}
    started = int(time.time()) if now is None else int(now)
    catalog = registry()
    symbol = rule.SYMBOL
    snapshot = {**snapshot,"symbol":symbol}
    strategy = {"version":rule.VERSION,"family":rule.FAMILY,"group":catalog["mapping"].get(symbol),
                "catalog_version":catalog["version"],"catalog_sha256":catalog["sha256"],
                "timeframes":["4h","1d"],"entry_type":"stop","experimental":True,
                "confidence_is_probability":False,"profitability_validated":False,
                "execution_model":"stop_entry_after_confirmation","historical_next_open_result_applies":False,
                "economic_admission":"not_independently_verified"}

    def skip(reason, **details):
        return {"symbol":symbol,"side":"skip","confidence":0.,"reasons":[reason],"strategy":strategy,**details}

    try:
        if (snapshot.get("stale") or (snapshot.get("fallback") or {}).get("used_cache")
                or not -5 <= started-int(snapshot["ts"])/1000 <= 600):
            return skip("stale_market_data")
        if snapshot.get("exchange","bingx") != "bingx":
            return skip("wrong_exchange")
        for setting in (deposit,risk_pct,lev):
            group._finite(setting)
        as_of = started//FOUR_HOURS*FOUR_HOURS
        detail = snapshot["contract"]
        if detail.get("symbol") != symbol or detail.get("active") is not True:
            return skip("active_matching_contract_required")
        tick = group._finite(detail["priceUnit"])
        price = group._finite(last_price_from_snapshot(snapshot))
        market = dict(markets or {})
        if symbol not in market:
            market[symbol] = group.history(symbol,as_of,snapshot)
        feature_cache = {}
        long = {"status":"no_setup","reason":disabled_long_reason}
        if allow_legacy_long:
            _, _, passports = group.catalog()
            passport = passports.get(symbol)
            if passport and passport.get("additional_benchmark"):
                reference = passport["additional_benchmark"]
                if reference not in market:
                    market[reference] = group.history(reference,as_of)
            long = group.candidate(symbol,"long",market,as_of=as_of,tick=tick,
                                   passport=passport,_feature_cache=feature_cache)
            if long["status"] == "technical_candidate_not_admitted":
                original = group.make_plan(snapshot,deposit,risk_pct,lev,margin,now=now,markets=market,
                                           market_checks=market_checks)
                if (original.get("primary") or {}).get("side") != "short":
                    return original
                return skip("conflicting_group_directions")
        raw = rule.candidate(symbol,market,as_of=as_of,tick=tick,feature_cache=feature_cache)
        if raw["status"] != "technical_candidate_not_admitted":
            prefix = "group_data_unavailable:" if raw["status"]=="blocked_data" else "group_no_setup:"
            return skip(prefix+raw["reason"],direction_decisions=[
                {"side":"long","status":long["status"],"reason":long.get("reason")},
                {"side":"short","status":raw["status"],"reason":raw["reason"]}])
        raw["group"] = strategy["group"]
        normalized = normalize_for_contract(snapshot,"short",raw["entry"],raw["stop"],
                                            raw["tp1"],raw["tp2"],deposit,risk_pct,lev)
        if normalized["errors"]:
            return skip("group_sizing:" + "/".join(normalized["errors"]))
        if any(normalized[k]!=raw[k] for k in ("entry","stop","tp1","tp2")):
            return skip("group_contract_rounding_changed_levels")
        expiry = as_of+rule.ENTRY_SECONDS
        now_at = int(time.time()) if now is None else started
        if not as_of <= now_at < expiry:
            return skip("group_setup_expired")
        if not raw["entry"] < price < raw["stop"]:
            return skip("group_trigger_already_used_or_invalidated")
        if market_checks:
            execution = group.check_execution_market(snapshot,raw,normalized,None if now is None else started)
            now_at = int(time.time()) if now is None else started
            group.check_unused_trigger(raw,now_at,price)
        else:
            # As with the original scanner, admission happens at publication,
            # not at ranking. The same turnover and contract-fee guard applies.
            ticker = snapshot.get("ticker",{}).get("data",{})
            if isinstance(ticker,list):
                ticker = ticker[0] if len(ticker)==1 else {}
            if group._finite(ticker.get("quoteVolume",ticker.get("amount24",0))) < 1_000_000:
                return skip("group_liquidity_turnover")
            fee = group._finite(detail.get("raw",{}).get("takerFeeRate"),positive=False)
            if fee > .01:
                return skip("invalid_contract_fee")
            execution = {"public_taker_fee":fee,"scanner_precheck_only":True}
        strategy.update(signal_time=as_of,entry_expires_at=expiry,verified_at=now_at,
                        max_holding_seconds=rule.HOLD_SECONDS,decision_key=raw["decision_key"],
                        breakdown_context=raw["breakdown_context"],execution_checks=execution)
        primary = {**normalized,"side":"short","confidence":1.,"entry_type":"stop",
                   "entry_expiry_bars":rule.ENTRY_SECONDS//FOUR_HOURS,"entry_expiry_seconds":expiry-now_at,
                   "max_holding_bars":rule.HOLD_SECONDS//FOUR_HOURS,"max_holding_seconds":rule.HOLD_SECONDS,
                   "tps":[{"price":raw["tp1"],"pct":.5},{"price":raw["tp2"],"pct":.5}],
                   "reasons":["trend_1d=down","regime=trend"]}
        plan = {"symbol":symbol,"price":price,"primary":primary,"alternate":None,
                "trend":{"1d":"down","regime":"trend"},"used_cache":False,
                "strategy":strategy,"lev":lev,"margin":margin}
        errors = plan_payload_errors(plan)
        return skip("invalid_group_plan:"+"/".join(errors)) if errors else plan
    except (ValueError,TypeError,KeyError,IndexError,ArithmeticError) as exc:
        reason = str(exc)
        return skip(reason if reason in group.MARKET_FILTER_REASONS else "group_data_rejected:"+reason[:160])
    except Exception as exc:
        logger.warning("BTC breakdown market unavailable error=%s",type(exc).__name__)
        return skip("group_market_unavailable",error_type=type(exc).__name__,error_code=getattr(exc,"code",None))


def prepare_for_publication(plan):
    """One final public quote, liquidity and minute-path check; expiry is 4H."""
    meta = plan.get("strategy") or {}
    try:
        primary = plan["primary"]
        started, expiry = meta["signal_time"], meta["entry_expires_at"]
        if (type(started) is not int or started%FOUR_HOURS or type(expiry) is not int
                or expiry-started!=rule.ENTRY_SECONDS or not started<=int(time.time())<expiry
                or meta["max_holding_seconds"]!=rule.HOLD_SECONDS or plan_payload_errors(plan)):
            return None
        raw = dict(primary, symbol=rule.SYMBOL,group=meta["group"],signal_time=started,
                   entry_expiry_seconds=rule.ENTRY_SECONDS,risk_price=primary["stop"]-primary["entry"])
        ticker = group._public().futures_ticker(rule.SYMBOL)
        snapshot = {"ticker":ticker,"contract":{"raw":{"takerFeeRate":meta["execution_checks"]["public_taker_fee"]}}}
        price = group._finite(last_price_from_snapshot(snapshot))
        execution = group.check_execution_market(snapshot,raw,primary,None)
        checked_at = int(time.time())
        group.check_unused_trigger(raw,checked_at,price)
        return {**plan,"price":price,"primary":{**primary,"entry_expiry_seconds":expiry-checked_at},
                "strategy":{**meta,"verified_at":checked_at,"execution_checks":execution}}
    except Exception as exc:
        if getattr(exc,"code",None)==100410:
            plan["publication_error_code"] = 100410
        logger.info("BTC breakdown publication rejected reason=%s",type(exc).__name__)
        return None
