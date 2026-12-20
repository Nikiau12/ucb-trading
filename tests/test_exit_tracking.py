import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from core.background_loops import _exit_minutes
from trading import bingx_snapshot
from trading.exit_tracking import track_exits


T = datetime(2026, 12, 20, 14, 0, tzinfo=timezone.utc)
M = timedelta(minutes=1)
LONG = dict(symbol="ETH_USDT", side="LONG", entry=100, stop=95, tp1=108, tp2=112,
            status="active", entry_hit_at=T)
SHORT = {**LONG, "side": "SHORT", "stop": 105, "tp1": 92, "tp2": 88}


def bar(offset, high=103, low=97, close=101):
    return dict(time=int((T + offset * M).timestamp()), high=high, low=low, close=close)


def test_eth_stop_wick_before_recovery_and_later_winning_quote():
    signal = dict(LONG, entry="1566.39", stop="1523.07", tp1="1620.54", tp2="1663.86")
    candle = bar(0, "1563.58", "1516.00", "1533.15")
    for price in (None, 1533.15, 1700):
        result = track_exits(signal, [candle], price, T + M)
        assert result["events"] == ["stop_reached"] and result["stop_hit_at"] == T


def test_sol_first_target_then_break_even_at_separate_minutes():
    signal = dict(LONG, entry=59.808, stop=58.648, tp1=61.257, tp2=62.417,
                  entry_hit_at=T - 51 * M)
    minutes = [bar(-51, 61.271, 60.194, 61.218)]
    minutes.extend(bar(n, 61.25, 60.1, 61.2) for n in range(-50, 0))
    minutes.append(bar(0, 61.280, 59.701, 60.160))
    result = track_exits(signal, minutes[::-1], 60.16, T + M)
    assert result["events"] == ["tp1_reached", "stop_reached"]
    assert (result["tp1_hit_at"], result["stop_hit_at"]) == (T - 51 * M, T)
    assert result["checked_minutes"] == 52


@pytest.mark.parametrize("signal,candle,events", [
    (LONG, bar(0, 112), ["tp1_reached", "tp2_reached"]),
    (LONG, bar(0, 115, 95), ["stop_reached"]),
    (SHORT, bar(0, 105, 87), ["stop_reached"]),
    (SHORT, bar(0, 102, 87), ["tp1_reached", "tp2_reached"]),
    (SHORT, bar(0, 102, 92, 99), ["tp1_reached"]),
    (SHORT, bar(0, 102, 92, 101), ["tp1_reached", "stop_reached"]),
    (dict(SHORT, status="tp1_reached", tp1_hit_at=T - M), bar(0, 100, 87, 97), ["stop_reached"]),
    (dict(SHORT, status="tp1_reached", tp1_hit_at=T - M), bar(0, 99, 88, 90), ["tp2_reached"]),
])
def test_existing_level_priority(signal, candle, events):
    result = track_exits(dict(signal, exit_path_checked_until=T), [candle], None, T + M)
    assert result["events"] == events


def test_partial_entry_and_tp1_minutes_do_not_reuse_earlier_extremes():
    signal = dict(LONG, entry_hit_at=T + timedelta(seconds=30))
    earlier = bar(-1, 120, 80)
    assert not track_exits(signal, [earlier, bar(0, 113, 90)], 102, T + M)["events"]
    assert track_exits(signal, [bar(0, 113, 90, 94)], 102, T + M)["stop_hit_at"] == T + M
    tp = dict(LONG, status="tp1_reached", tp1_hit_at=T + timedelta(seconds=5))
    assert not track_exits(tp, [bar(0, 109, 97)], 102, T + M)["events"]
    assert track_exits(tp, [bar(0, 113, 97)], 102, T + M)["events"] == ["tp2_reached"]
    assert track_exits(tp, [bar(0, 109, 97, 99)], 102, T + M)["events"] == ["stop_reached"]


def test_forming_bar_ignored_and_fast_tick_still_applies_after_history():
    now = T + timedelta(seconds=36)
    result = track_exits(LONG, [bar(0, low=93)], 102, now)
    assert result["events"] == [] and result["exit_path_checked_until"] == T
    result = track_exits(LONG, [], 94, now)
    assert result["stop_hit_at"] == now
    result = track_exits(LONG, [bar(0, 109), bar(1, 113)], 99, now + M)
    assert result["tp1_hit_at"] == T and result["stop_hit_at"] == now + M


def test_tp1_confirmed_at_close_protects_whole_next_bar_after_restart():
    signal = dict(LONG, entry_hit_at=T + timedelta(seconds=12))
    first = track_exits(signal, [bar(0, 110, 96, 109)], 109, T + M)
    assert first["tp1_hit_at"] == T + M
    next_bar = bar(1, 109, 99, 108)
    resumed = track_exits({**signal, **first}, [next_bar], 108, T + 2 * M)
    assert resumed["stop_hit_at"] == T + M


@pytest.mark.parametrize("gap", [
    [], [bar(1, low=0)], [bar(1, high="NaN")], [bar(1, high="inf")],
    [bar(1, high=97)], [bar(1), bar(1, low=93)], [{"time": "invalid"}],
])
def test_unverified_minute_blocks_newer_data_then_retries(gap):
    now = T + 3 * M
    first = track_exits(LONG, [bar(0), *gap, bar(2, high=114)], 114, now)
    assert first["events"] == [] and first["exit_path_pending"]
    assert first["exit_path_checked_until"] == T + M
    retry = track_exits({**LONG, **first}, [bar(0, 115), bar(1, low=94), bar(2, 114)], 114, now)
    assert retry["stop_hit_at"] == T + M and not retry["exit_path_pending"]


def test_check_completed_minutes_before_expiry_without_using_post_expiry_prices():
    expiring = dict(LONG, holding_expires_at=T + M + timedelta(seconds=10))
    assert track_exits(expiring, [bar(0, low=94)], 99, T + 2 * M)["status"] == "stopped"
    result = track_exits(expiring, [bar(0), bar(1, low=93)], 114, T + 2 * M)
    assert result["events"] == ["expired"]
    assert track_exits(expiring, [], 114, T + 2 * M)["exit_path_pending"]


def test_bingx_bounds_and_conversion(monkeypatch):
    def fetch(path, params, timeout):
        assert path == "/openApi/swap/v3/quote/klines"
        assert params == dict(symbol="ETH-USDT", interval="1m", limit=1,
                              startTime=1797775200000, endTime=1797775259999)
        return {"data": [dict(bar(0), time=1797775200000, open=102)]}
    monkeypatch.setattr(bingx_snapshot, "http_get", fetch)
    rows = bingx_snapshot.futures_kline("ETH_USDT", "1m", 1, start=1797775200, end=1797775260)
    assert rows["data"][0]["time"] == 1797775200


def test_shared_page_and_restart_after_more_than_1000_minutes():
    calls, cache = [], {}
    now = T + 1002 * M

    def candles(symbol, interval, limit, *, start, end):
        calls.append((symbol, interval, limit))
        return [dict(bar(0), time=t) for t in range(start, end, 60)]

    async def load(signals):
        await _exit_minutes(SimpleNamespace(_public_signal_candles=candles),
                            asyncio.get_running_loop(), signals, now, cache)

    asyncio.run(load([LONG, SHORT]))
    assert calls == [("ETH_USDT", "1m", 1000)]
    first = track_exits(LONG, cache["ETH_USDT"], 114, now)
    assert first["exit_path_pending"] and first["status"] == "active"
    cache.clear()
    resumed = {**LONG, **first}
    asyncio.run(load([resumed]))
    assert calls[-1] == ("ETH_USDT", "1m", 2)
    second = track_exits(resumed, cache["ETH_USDT"], 114, now)
    assert second["status"] == "tp2_reached" and second["checked_minutes"] == 2
    asyncio.run(load([dict(LONG, exit_path_checked_until=now)]))
    assert len(calls) == 2
