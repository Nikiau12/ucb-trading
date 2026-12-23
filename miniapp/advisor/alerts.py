"""Notifications only after opt-in. Events have both a deduplication key and a short expiry."""

import time
from datetime import datetime
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from . import briefing, dialogue, market, store, views


def quiet(p, at):
    hour = at.hour
    return (
        p.quiet_start <= hour < p.quiet_end
        if p.quiet_start <= p.quiet_end
        else hour >= p.quiet_start or hour < p.quiet_end
    )


def allowed(p, kind, at):
    if not p or not getattr(p, kind, False):
        return False
    if quiet(p, at) and not (kind == "critical" and p.overnight):
        return False
    return p.frequency != "minimal" or kind in ("critical", "reports")


def queue(db, uid, p, at, kind, key, body, life=1800, *, morning_context=None):
    if not allowed(p, kind, at):
        return
    if kind in ("behavior", "important"):
        count = db.execute(
            """SELECT count(*) FROM advisor_events WHERE uid=%s AND kind=%s AND
                      created_at>now()-interval '1 day'""",
            (uid, kind),
        ).fetchone()[0]
        if count >= (2 if p.frequency == "active" else 1):
            return
    db.execute(
        """INSERT INTO advisor_events(uid,event_key,kind,body,morning_context,expires) VALUES(%s,%s,%s,%s,%s,
                now()+%s*interval '1 second') ON CONFLICT DO NOTHING""",
        (
            uid,
            key,
            kind,
            body[:3550],
            Jsonb(morning_context) if morning_context else None,
            life,
        ),
    )


def morning_report(db, uid, p, at, today):
    key = "am" + today
    if (
        not allowed(p, "reports", at)
        or db.execute(
            "SELECT 1 FROM advisor_events WHERE uid=%s AND event_key=%s", (uid, key)
        ).fetchone()
    ):
        return
    previous = db.execute(
        """SELECT max(sent) FROM advisor_events WHERE uid=%s AND event_key LIKE 'am2%%' AND sent IS NOT NULL""",
        (uid,),
    ).fetchone()[0]
    frames = store.cache(db, "market", market.H + 300) or {}
    intraday = store.cache(db, "intraday", 1100) or {}
    news, _ = views.sources(db)
    bea = store.cache(db, "briefing_bea", 2 * market.DAY) or []
    media = store.cache(db, "advisor_signal_media", 3600) or {}
    coins = dialogue._overview_scope({"market": dict.fromkeys(market.COINS)}, p, None)
    coins = sorted(coins or ("BTC",), key=lambda coin: coin != "BTC")
    body, context = briefing.edition(
        at, previous, coins, frames, intraday, news, bea, media
    )
    queue(
        db,
        uid,
        p,
        at,
        "reports",
        key,
        body,
        3600,
        morning_context=context if p.external and context["articles"] else None,
    )


def evaluate(db, uid, now=None):
    p, _ = store.profile(db, uid, True)
    if not p:
        return
    at = datetime.fromtimestamp(now or time.time(), ZoneInfo(p.zone))
    today = at.date().isoformat()
    data = views.dashboard(db, uid, p)
    account = db.execute(
        """SELECT conditions,failed_since FROM advisor_accounts WHERE uid=%s""", (uid,)
    ).fetchone()
    previous = account[0] if account else {}
    if account:
        # Two separate exchange snapshots are needed before escalating an unverified stop.
        state = {k: 1 for k in data["alert"]}
        last = previous.get("_time")
        state["_time"] = data.get("account_at")
        flags = {}
        if account[1] and at.timestamp() - account[1].timestamp() >= 180:
            flags["sync"] = "Сверка с BingX недоступна. Проверь позиции на бирже."
            state["sync"] = 1
        if data["portfolio"]:
            for k, text in data["alert"].items():
                if k.startswith("corr"):
                    if k not in previous:
                        queue(db, uid, p, at, "important", today + k, text)
                    continue
                if k.startswith("stop"):
                    if previous.get(k) != 2 and (
                        k not in previous or last == data.get("account_at")
                    ):
                        continue
                    state[k] = 2
                flags[k] = text
        if flags and p.critical and allowed(p, "critical", at):
            new = [v for k, v in flags.items() if not previous.get("sent", {}).get(k)]
            if new:
                key = (
                    "risk-"
                    + str(int(at.timestamp()))
                    + "-"
                    + str(data.get("account_at"))
                )
                queue(
                    db,
                    uid,
                    p,
                    at,
                    "critical",
                    key,
                    "Контроль риска · " + at.strftime("%H:%M") + "\n" + "\n".join(new),
                    300,
                )
            state["sent"] = {k: True for k in flags}
        if not flags:
            db.execute(
                "DELETE FROM advisor_events WHERE uid=%s AND kind='critical' AND sent IS NULL",
                (uid,),
            )
        if data["portfolio"]:
            for item in data["portfolio"]["positions"]:
                row = data["market"].get(item["coin"])
                if row:
                    key = "market" + item["coin"]
                    if previous.get(key) and previous[key] != row["h4"]:
                        queue(
                            db,
                            uid,
                            p,
                            at,
                            "important",
                            key + str(row["at"]),
                            dialogue.market_text(data, p, item["coin"]),
                        )
                    state[key] = row["h4"]
        if not data["portfolio"]:
            state.update(
                {k: v for k, v in previous.items() if k != "sync" and k != "sent"}
            )
        db.execute(
            "UPDATE advisor_accounts SET conditions=%s WHERE uid=%s",
            (Jsonb(state), uid),
        )
    if p.important:
        for x in data["news"]:
            delta = x["time"] - at.timestamp()
            if not x["official"]:
                continue
            if (x["scheduled"] and not x["date_only"] and 0 < delta <= 3600) or (
                not x["scheduled"] and -1200 < delta <= 0
            ):
                queue(
                    db,
                    uid,
                    p,
                    at,
                    "important",
                    "story-" + x["url"][:160] + str(x["time"]),
                    x["title"] + " · " + dialogue.when(x["time"], p) + "\n" + x["url"],
                    900,
                )
    r = data["journal"]
    if r and r["trades"]:
        newest = r["trades"][0]
        if 0 <= at.timestamp() - newest["closed"] <= 1800:
            for x in r["observations"]:
                if newest["id"] in x.get("examples", []) and not x["small"]:
                    queue(
                        db,
                        uid,
                        p,
                        at,
                        "behavior",
                        "trade-" + newest["id"],
                        f"{x['title']} · {x['n']} случаев за доступный период. Средний результат {x['avg']} USDT, остальные {x['other_avg']} USDT.",
                    )
                    break
    if p.reports and at.minute < 15:
        if at.hour == p.morning:
            morning_report(db, uid, p, at, today)
        if at.hour == p.evening and r:
            if at.day == 1 or at.weekday() == 6:
                days = 30 if at.day == 1 else 7
                report = views.dashboard(db, uid, p, days)
                queue(
                    db,
                    uid,
                    p,
                    at,
                    "reports",
                    "review" + today,
                    dialogue.journal_text(report, p),
                    3600,
                )
            elif (
                r["trades"]
                and datetime.fromtimestamp(r["trades"][0]["closed"], at.tzinfo).date()
                == at.date()
            ):
                queue(
                    db,
                    uid,
                    p,
                    at,
                    "reports",
                    "pm" + today,
                    dialogue.journal_text(views.dashboard(db, uid, p, 1), p),
                    3600,
                )
