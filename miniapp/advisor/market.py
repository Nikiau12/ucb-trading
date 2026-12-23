"""Causal market context, independent of admission and trade lifecycle rules."""

import math
import time
from bisect import bisect_right
from statistics import mean

H = 14400
DAY = 86400
LABEL = {"U": "рост", "D": "падение", "T": "переход", "R": "боковик", "?": "нет данных"}
COINS = ("BTC", "ETH", "SOL", "DOT", "SUI")


def average(xs, n, wilder=False):
    out = [None] * len(xs)
    start = next((i for i, x in enumerate(xs) if x is not None), len(xs))
    first = start + n - 1
    if first < len(xs):
        out[first] = mean(xs[start : first + 1])
        alpha = 1 / n if wilder else 2 / (n + 1)
        for i in range(first + 1, len(xs)):
            out[i] = out[i - 1] + alpha * (xs[i] - out[i - 1])
    return out


def features(bars):
    c = [x[3] for x in bars]
    tr, plus, minus = [None], [None], [None]
    for a, b in zip(bars, bars[1:]):
        hi, lo = b[1], b[2]
        up, down = hi - a[1], a[2] - lo
        tr.append(max(hi - lo, abs(hi - a[3]), abs(lo - a[3])))
        plus.append(up if up > 0 and up > down else 0.0)
        minus.append(down if down > 0 and down > up else 0.0)
    atr, p, m = [average(x, 14, True) for x in (tr, plus, minus)]
    adx = average(
        [
            None if x is None else 100 * abs(x - y) / (x + y) if x + y else 0.0
            for x, y in zip(p, m)
        ],
        14,
        True,
    )
    return c, average(c, 20), average(c, 50), atr, adx


def regime(f, i):
    c, a, b, atr, adx = f
    if i < 50:
        return "?"

    def direction(j):
        if adx[j] >= 20:
            if c[j] > a[j] > b[j] and a[j] > a[j - 3]:
                return "U"
            if c[j] < a[j] < b[j] and a[j] < a[j - 3]:
                return "D"
        return "T"

    side = direction(i)
    if side != "T" and side == direction(i - 1):
        return side
    return "R" if adx[i] < 20 and abs(a[i] - b[i]) <= atr[i] * 0.5 else "T"


def evaluate(rows, now=None):
    now = int(time.time()) if now is None else now
    closed = sorted(
        (int(r["time"]), *[float(r[k]) for k in ("high", "low", "close", "volume")])
        for r in rows
        if int(r["time"]) + H <= now
    )
    if len(closed) < 330 or closed[-1][0] + H != now // H * H:
        return None
    if any(
        t % H
        or not 0 < lo <= v <= hi
        or vol < 0
        or not all(map(math.isfinite, (hi, lo, v, vol)))
        or (i and t - closed[i - 1][0] != H)
        for i, (t, hi, lo, v, vol) in enumerate(closed)
    ):
        return None
    days = []
    for i, r in enumerate(closed):
        if i >= 5 and (r[0] + H) % DAY == 0:
            batch = closed[i - 5 : i + 1]
            days.append(
                (
                    r[0] + H - DAY,
                    max(b[1] for b in batch),
                    min(b[2] for b in batch),
                    r[3],
                )
            )
    f = features(closed)
    d = features(days)
    dates = [x[0] + DAY for x in days]
    held = "T"
    states = []
    for i in range(50, len(closed)):
        state = regime(f, i)
        if state != "T":
            held = state
        elif held == "U" and all(f[0][j] < f[2][j] for j in (i - 1, i)):
            held = "T"
        elif held == "D" and all(f[0][j] > f[2][j] for j in (i - 1, i)):
            held = "T"
        end = closed[i][0] + H
        j = bisect_right(dates, end) - 1
        if j < 50:
            continue
        move = abs(d[0][j] - d[0][j - 10])
        path = sum(abs(d[0][k] - d[0][k - 1]) for k in range(j - 9, j + 1))
        k2 = "R" if move <= 0.2 * path and move <= d[3][j] else held
        adx = f[4][i]
        k3 = "R" if adx < 20 else "T" if adx < 25 else held
        states.append([end, regime(d, j), held, k2, k3])
    if not states:
        return None
    _, daily, h4, k2, k3 = states[-1]
    c = f[0]
    base = mean(x[4] for x in closed[-21:-1])
    return dict(
        at=states[-1][0],
        daily=daily,
        h4=h4,
        k2=k2,
        k3=k3,
        adx=round(f[4][-1], 1),
        atr=round(f[3][-1] * 100 / c[-1], 3),
        price=c[-1],
        change=round((c[-1] / c[-7] - 1) * 100, 2),
        low=min(r[2] for r in closed[-20:]),
        high=max(r[1] for r in closed[-20:]),
        volume=round(closed[-1][4] / base, 2) if base else None,
        history=states[-560:],
        returns=[round(c[i] / c[i - 1] - 1, 8) for i in range(-42, 0)],
        closes=[[r[0] + H, r[3], r[1]] for r in closed[-43:]],
    )


def at_entry(market, coin, ts):
    for row in reversed(market.get(coin, {}).get("history", ())):
        if row[0] <= ts < row[0] + H:
            return row[1]
    return "?"


def intraday(rows, now):
    """Two timeframes from one continuous stream. Discard the still-open 15m interval."""
    closed = sorted(
        (int(r["time"]), *[float(r[k]) for k in ("high", "low", "close", "volume")])
        for r in rows
        if int(r["time"]) + 900 <= now
    )
    if (
        len(closed) < 220
        or closed[-1][0] + 900 != now // 900 * 900
        or any(
            ts % 900
            or not 0 < lo <= c <= hi
            or v < 0
            or not all(map(math.isfinite, (hi, lo, c, v)))
            or (i and ts - closed[i - 1][0] != 900)
            for i, (ts, hi, lo, c, v) in enumerate(closed)
        )
    ):
        return None
    hourly = []
    for i in range(3, len(closed)):
        end = closed[i][0] + 900
        if end % 3600:
            continue
        block = closed[i - 3 : i + 1]
        hourly.append(
            (
                end - 3600,
                max(r[1] for r in block),
                min(r[2] for r in block),
                block[-1][3],
            )
        )
    return dict(
        at=closed[-1][0] + 900,
        price=closed[-1][3],
        m15=regime(features(closed), len(closed) - 1),
        h1=regime(features(hourly), len(hourly) - 1),
        closes=[[r[0] + 900, r[3], r[1]] for r in closed[-193:]],
    )


def correlation(a, b):
    x, y = a.get("returns"), b.get("returns")
    if not x or not y or len(x) != len(y) or a["at"] != b["at"]:
        return None
    mx, my = mean(x), mean(y)
    norm = (sum((i - mx) ** 2 for i in x) * sum((j - my) ** 2 for j in y)) ** 0.5
    return (
        round(sum((i - mx) * (j - my) for i, j in zip(x, y)) / norm, 2)
        if norm
        else None
    )


def public(market):
    return {
        k: {n: v for n, v in row.items() if n not in ("history", "returns", "closes")}
        for k, row in market.items()
    }
