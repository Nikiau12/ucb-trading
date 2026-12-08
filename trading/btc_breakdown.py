"""Opt-in BTC short: confirmed 4H breakdown, pending stop-entry only.

The technical decision mirrors the archived next-open study. The published
trigger is a different execution model: one quote tick below the signal bar.
This module does not fetch markets, publish signals or place orders.
"""
from dataclasses import dataclass
from decimal import Decimal
import math

from evaluation.sector_data import DAY, FOUR_HOURS, digest
from evaluation.sector_entries import features, rma, round_price


SYMBOL = "BTC_USDT"
VERSION = "btc-4h-breakdown-stop-v1"
FAMILY = "btc_4h_breakdown_stop"
ENABLE_ENV = "BINGX_BTC_SHORT_PROFILE"
LOOKBACK = 20
WATCH_BARS = 6
WARMUP_DAYS = 120
PAD_ATR = .1
ATR_PERIOD = 14
STOP_ATR = 2.
TARGETS_R = (1.25, 2.25)
ENTRY_SECONDS = FOUR_HOURS
HOLD_SECONDS = 4*DAY


@dataclass(frozen=True)
class Breakdown:
    as_of: int
    floor: float
    low: float
    close: float
    atr: float
    daily_as_of: int
    ema20: float
    ema50: float


def breakdowns(feature):
    """Yield short decisions from fully closed bars; no other side is changed."""
    bars, days = feature["bars"], feature["daily"]
    fast, slow = feature["d"]["ema20"], feature["d"]["ema50"]
    # Use the same initial true range and Wilder smoothing as the frozen trial.
    values = [bars[0].h-bars[0].l]
    values += [max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(bars,bars[1:])]
    atr = rma(values,ATR_PERIOD)
    day, watch = -1, None
    for i in range(LOOKBACK,len(bars)):
        b = bars[i]
        as_of = b.ts+FOUR_HOURS
        while day+1 < len(days) and days[day+1].ts+DAY <= as_of:
            day += 1
        if day+1 < WARMUP_DAYS or not atr[i-1] or not atr[i]:
            continue
        if watch is not None:
            origin, floor, pad = watch
            if as_of-origin >= WATCH_BARS*FOUR_HOURS or b.c > floor+pad:
                watch = None
        floor = min(x.l for x in bars[i-LOOKBACK:i])
        pad = PAD_ATR*atr[i-1]
        if watch is None and b.c < floor-pad:
            # A breakdown consumes a watch even if the higher timeframe vetoes
            # entry. Do not emit each subsequent low in the same episode.
            watch = (as_of,floor,pad)
            if fast[day] < slow[day]:
                yield Breakdown(as_of, floor, b.l, b.c, atr[i], days[day].ts+DAY, fast[day], slow[day])


def levels(event,tick):
    if not math.isfinite(tick) or tick<=0:
        raise ValueError("Positive finite BTC tick required")
    # Subtract in decimal so e.g. 99.1 - 0.1 cannot round down two ticks.
    rounded_low = Decimal(str(round_price(event.low,tick,False)))
    entry = float(rounded_low - Decimal(str(tick)))
    stop = round_price(entry+STOP_ATR*event.atr,tick,True)
    risk = stop-entry
    tp1,tp2 = [round_price(entry-r*risk,tick,True) for r in TARGETS_R]
    if not 0 < tp2 < tp1 < entry < stop:
        raise ValueError("Invalid BTC breakdown levels")
    return {"entry":entry,"stop":stop,"tp1":tp1,"tp2":tp2,"risk_price":risk}


def candidate(symbol, market, *, as_of, tick, feature_cache):
    if symbol != SYMBOL:
        raise ValueError("BTC breakdown is restricted to BTC_USDT")
    try:
        k = (symbol,as_of)
        if k not in feature_cache:
            feature_cache[k] = features(market[symbol],as_of)
        f = feature_cache[k]
        if f["d"]["ema20"][-1] >= f["d"]["ema50"][-1]:
            return {"status":"no_setup","reason":"daily_regime"}
        event = next((b for b in breakdowns(f) if b.as_of==as_of),None)
        if event is None:
            return {"status":"no_setup","reason":"price_confirmation"}
    except (KeyError,ValueError,TypeError,IndexError,ArithmeticError) as exc:
        return {"status":"blocked_data","reason":str(exc)}
    try:
        prices = levels(event,tick)
    except (ValueError,ArithmeticError):
        return {"status":"no_setup","reason":"price_confirmation"}
    return {**prices,"symbol":symbol,"status":"technical_candidate_not_admitted",
            "side":"short","daily_regime":"down","family":FAMILY,
            "signal_time":as_of,"max_holding_seconds":HOLD_SECONDS,"entry_expiry_seconds":ENTRY_SECONDS,
            "decision_key":digest({"version":VERSION,"symbol":symbol,"side":"short","signal_time":as_of}),
            "breakdown_context":{"lookback_4h":LOOKBACK,"prior_floor":event.floor,"confirmed_close":event.close,
                                 "confirmed_low":event.low,"atr_4h":event.atr,"daily_closed_at":event.daily_as_of,
                                 "ema20_1d":event.ema20,"ema50_1d":event.ema50}}
