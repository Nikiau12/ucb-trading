from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

try:
    import bingx_snapshot as snap
except ImportError:
    from trading import bingx_snapshot as snap
from miniapp.signal_markets import pair_symbol, profile_for
from miniapp.signal_preferences import PILOT_SYMBOLS
from trading import active_plan as core

logger = logging.getLogger(__name__)


def _conf(plan: Dict) -> float:
    if plan.get("side") == "skip":
        return float(plan.get("confidence", 0) or 0)
    return float((plan.get("primary") or {}).get("confidence", 0) or 0)


def _scan_symbol_plans(
    symbol: str,
    deposit: float,
    risk_pct: float,
    lev: float,
    margin: str,
    stop_event: Optional[threading.Event] = None,
    *,
    requested_sides: Optional[tuple[str, ...]] = None,
) -> list[Dict[str, Any]]:
    def rate_limited():
        return {"symbol": symbol, "side": "skip", "confidence": 0,
                "reasons": ["group_market_unavailable"],
                "error_type": "BingxAPIError", "error_code": 100410}
    if stop_event is not None and stop_event.is_set():
        return [rate_limited()]
    try:
        # Reject unsupported markets before requesting a ticker or history.
        if profile_for(symbol) is None:
            return [core.make_plan({"symbol": symbol}, deposit, risk_pct, lev, margin)]
        symbol = pair_symbol(symbol)
        sides = None if requested_sides is None else core.requested_scan_sides(symbol, requested_sides)
        if sides == ():
            return [{"symbol": symbol, "side": "skip", "confidence": 0.,
                     "reasons": ["group_no_setup:direction_not_enabled"]}]
        snapshot = snap.build_group_snapshot(symbol)
        if stop_event is not None and stop_event.is_set():
            return [rate_limited()]
        if sides is None:
            result = core.make_plan(snapshot, deposit=deposit, risk_pct=risk_pct, lev=lev,
                                    margin=margin, market_checks=False)
            if stop_event is not None and result.get("error_code") == 100410:
                stop_event.set()
            return [result]
        results = []
        for side in sides:
            if stop_event is not None and stop_event.is_set():
                results.append({**rate_limited(), "requested_side": side})
                break
            result = core.make_requested_scan_plan(snapshot, deposit, risk_pct, lev, margin, requested_side=side)
            results.append({**result, "requested_side": side})
            if result.get("error_code") == 100410:
                if stop_event is not None:
                    stop_event.set()
                break
        return results
    except Exception as e:
        if stop_event is not None and getattr(e, "code", None) == 100410:
            stop_event.set()
        logger.warning("scan_symbol %s error=%s code=%s", symbol, type(e).__name__, getattr(e, "code", None))
        return [{"symbol": symbol, "side": "skip", "confidence": 0,
                 "reasons": ["group_market_unavailable"],
                 "error_type": type(e).__name__, "error_code": getattr(e, "code", None)}]


def scan_symbol(symbol, deposit, risk_pct, lev, margin, stop_event=None):
    """Legacy single-plan API for callers not using personal delivery."""
    return _scan_symbol_plans(symbol, deposit, risk_pct, lev, margin, stop_event)[0]


def scan_all(
    symbols: List[str],
    *,
    deposit: float,
    risk_pct: float,
    lev: float,
    margin: str,
    workers: int = 10,
    directions: Optional[dict[str, tuple[str, ...]]] = None,
) -> List[Dict[str, Any]]:
    started_at = time.monotonic()
    symbols = list(dict.fromkeys(pair_symbol(symbol) for symbol in symbols if profile_for(symbol) is not None))
    if directions is not None:
        symbols = [symbol for symbol in symbols if symbol in PILOT_SYMBOLS and directions.get(symbol)]
    if not symbols:
        return []
    if directions is None:
        try:
            # One current whole-market ticker snapshot, rather than N identical
            # requests. Individual tickers still refresh when this cache expires.
            snap.cached_futures_all_tickers()
        except Exception as exc:
            logger.warning("scanner ticker warmup unavailable error=%s", type(exc).__name__)
            if getattr(exc, "code", None) == 100410:
                return [{"symbol": sym, "side": "skip", "confidence": 0,
                         "reasons": ["group_market_unavailable"],
                         "error_type": type(exc).__name__, "error_code": 100410}
                        for sym in symbols]
    results: List[Dict[str, Any]] = []
    stop_event = threading.Event()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [
            ex.submit(_scan_symbol_plans, sym, deposit, risk_pct, lev, margin, stop_event,
                      requested_sides=None if directions is None else directions[sym])
            for sym in symbols
        ]
        for f in as_completed(futures):
            results.extend(f.result())
    if directions is None:
        results.sort(key=_conf, reverse=True)
    else:
        # Stable ties even when requests finish in a different order.
        results.sort(key=lambda row: (-_conf(row), row["symbol"], row.get("requested_side", "")))
    logger.info(
        "scan_all completed requested=%s completed=%s failed=%s stale=%s duration_seconds=%.2f workers=%s",
        len(symbols),
        len(results),
        sum(r.get("reasons") == ["group_market_unavailable"] for r in results),
        sum(bool(result.get("used_cache")) for result in results),
        time.monotonic() - started_at,
        workers,
    )
    return results
