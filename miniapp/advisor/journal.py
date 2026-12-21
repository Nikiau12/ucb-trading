"""Wallet cash flows, fills and closed positions are different ledgers. Never add them together."""

from collections import defaultdict
from datetime import datetime, timedelta
from statistics import mean
from zoneinfo import ZoneInfo

from .market import DAY, LABEL, at_entry

CASH = {"REALIZED_PNL", "TRADING_FEE", "FUNDING_FEE", "GTD_PRICE", "INSURANCE_CLEAR"}


def stamp(t, zone):
    return datetime.fromtimestamp(t, ZoneInfo(zone))


def flow(rows):
    amounts = defaultdict(float)
    for item in rows:
        amounts[item["type"]] += item["amount"]
    return {
        **{k: round(v, 6) for k, v in amounts.items()},
        "net": round(sum(v for k, v in amounts.items() if k in CASH), 6),
    }


def pnl_stats(items):
    positives = [x for x in items if x > 0]
    negatives = [x for x in items if x < 0]
    peak = loss = running = seq = streak = 0
    for v in items:
        running += v
        peak = max(running, peak)
        loss = max(loss, peak - running)
        seq = seq + 1 if v < 0 else 0
        streak = max(streak, seq)
    return dict(
        count=len(items),
        net=round(sum(items), 6),
        wins=len(positives),
        losses=len(negatives),
        win_rate=round(len(positives) / len(items) * 100, 1) if items else None,
        avg_win=round(mean(positives), 4) if positives else None,
        avg_loss=round(mean(negatives), 4) if negatives else None,
        expectancy=round(mean(items), 4) if items else None,
        profit_factor=round(sum(positives) / -sum(negatives), 2) if negatives else None,
        drawdown=round(loss, 4),
        loss_streak=streak,
    )


def analyze(closed, flows, zone, now, market, events=(), pause=12, focus=None):
    trades = sorted(
        (t for t in closed if not focus or focus == t["coin"]),
        key=lambda t: t["closed"],
    )
    flows = [x for x in flows if not focus or x["coin"] == focus]
    by = defaultdict(list)
    days = defaultdict(float)
    for x in flows:
        if x["type"] in CASH:
            days[stamp(x["ts"], zone).date().isoformat()] += x["amount"]
    checks = defaultdict(list)
    last = {}
    streak = 0
    recent = defaultdict(int)
    size_changes = []
    streak_changes = []
    # Only use outcomes already known at entry for behavioural traits.
    ordered = sorted(trades, key=lambda t: t["opened"])
    cursor = 0
    kept = []
    retained_ids = set()
    last_retained = {}
    for t in ordered:
        start = t["opened"]
        while cursor < len(trades) and trades[cursor]["closed"] < start:
            prev = trades[cursor]
            last[prev["coin"]] = prev
            if prev["id"] in retained_ids:
                last_retained[prev["coin"]] = prev
            streak = streak + 1 if prev["net"] < 0 else 0
            cursor += 1
        prev = last.get(t["coin"])
        reentry = prev and prev["net"] < 0 and start - prev["closed"] <= pause * 3600
        if reentry:
            checks["Повторный вход после убытка"].append(t)
        # Replay only retained trades. Skip until the last retained loss has aged out.
        latest = last_retained.get(t["coin"])
        if not (
            latest and latest["net"] < 0 and start - latest["closed"] <= pause * 3600
        ):
            kept.append(t)
            retained_ids.add(t["id"])
        if streak >= 2:
            checks["После двух убытков"].append(t)
        if streak >= 3:
            checks["После трёх убытков"].append(t)
        if cursor and trades[cursor - 1]["net"] < 0:
            old = trades[cursor - 1]
            if old.get("size") and t.get("size"):
                change = (t["size"] / old["size"] - 1) * 100
                size_changes.append(change)
                if streak >= 2:
                    streak_changes.append(change)
            if (
                old.get("leverage")
                and t.get("leverage")
                and t["leverage"] > old["leverage"]
            ):
                checks["Рост плеча после убытка"].append(t)
        d = stamp(start, zone)
        phase = t.get("phase") or at_entry(market, t["coin"], start)
        if (phase, t["side"]) in {("U", "SHORT"), ("D", "LONG")}:
            checks["Против дневного тренда"].append(t)
        near = next(
            (
                x
                for x in events
                if x.get("scheduled")
                and not x.get("date_only")
                and abs(x["time"] - start) <= 3600
            ),
            None,
        )
        if near:
            checks[
                "За час до события" if start < near["time"] else "Час после события"
            ].append(t)
        if t.get("initial") in ("unconfirmed", "partial"):
            checks["Без полного подтверждения стопа при наблюдении"].append(t)
        if t.get("over"):
            checks["Превышение своего риска при наблюдении"].append(t)
        day = d.date().isoformat()
        recent[day] += 1
        if recent[day] > 3:
            checks["С четвёртой сделки за день"].append(t)
        for key in (
            t["coin"],
            t["side"],
            t["coin"] + " " + t["side"],
            f"{d.hour:02d} ч",
            ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][d.weekday()],
            LABEL[phase],
            t.get("source") or "Связь с сигналом неизвестна",
            "До часа"
            if t["closed"] - start < 3600
            else "От часа"
            if t["closed"] - start < DAY
            else "От суток",
        ):
            by[key].append(t)
    observations = []
    for title, subset in checks.items():
        ids = {x["id"] for x in subset}
        rest = [x for x in trades if x["id"] not in ids]
        stat = pnl_stats([x["net"] for x in sorted(subset, key=lambda x: x["closed"])])
        observations.append(
            dict(
                title=title,
                n=len(ids),
                net=stat["net"],
                losses=stat["losses"],
                avg=stat["expectancy"],
                other_avg=round(mean(x["net"] for x in rest), 4) if rest else None,
                small=min(len(ids), len(rest)) < 20,
                examples=[x["id"] for x in subset[-5:]],
            )
        )
    for sign, label in ((1, "Прибыльные"), (-1, "Убыточные")):
        lengths = [
            (x["closed"] - x["opened"]) / 60 for x in trades if x["net"] * sign > 0
        ]
        if lengths:
            observations.append(
                dict(
                    title=label + " · среднее время в минутах",
                    n=len(lengths),
                    value=round(mean(lengths), 1),
                )
            )
    for values, title in [
        (size_changes, "после убытка"),
        (streak_changes, "после двух убытков"),
    ]:
        if values:
            observations.append(
                dict(
                    title="Изменение номинала, % " + title,
                    n=len(values),
                    value=round(mean(values), 2),
                )
            )
    scenario = pnl_stats([x["net"] for x in sorted(kept, key=lambda x: x["closed"])])
    scenario.update(pause_hours=pause, skipped=len(trades) - len(kept))
    return dict(
        stats=pnl_stats([x["net"] for x in trades]),
        wallet=flow(flows),
        days={k: round(days[k], 4) for k in sorted(days)},
        groups={
            k: pnl_stats([x["net"] for x in sorted(v, key=lambda x: x["closed"])])
            for k, v in by.items()
        },
        observations=observations,
        scenario=scenario,
        trades=[
            dict(x, phase=x.get("phase") or at_entry(market, x["coin"], x["opened"]))
            for x in trades[-60:][::-1]
        ],
    )


def losses(rows, balance, zone, now, since):
    if not balance or not since:
        return {}
    today = stamp(now, zone).replace(hour=0, minute=0, second=0, microsecond=0)
    results = {}
    for key, begin in [
        ("daily", today),
        ("weekly", today - timedelta(days=today.weekday())),
    ]:
        if since > begin.timestamp():
            continue
        sample = [r for r in rows if r["ts"] >= begin.timestamp()]
        opening = balance - sum(r["amount"] for r in sample)
        if opening > 0:
            results[key] = max(0, -100 * flow(sample)["net"] / opening)
    return results
