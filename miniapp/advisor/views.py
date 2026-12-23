"""One owner-bound read model for chat, the dashboard and background alerts."""

import time

from . import broker, feeds, journal, market, risk, store

if __package__ == "advisor":
    import groups
    import signal_markets
    from signal_history import PAID_SIGNALS_SQL, TRACKING_SQL
else:
    from .. import groups, signal_markets
    from ..signal_history import PAID_SIGNALS_SQL, TRACKING_SQL


def sources(db):
    data = store.cache(db, "news", 7200) or {}
    return data.get("items", []), data.get("failed", [])


def signal(db, uid, number=None):
    # Support a paid user's shared cards only inside their actual Mini App feed.
    paid = db.execute(
        "SELECT 1 FROM subscriptions WHERE telegram_user_id=%s AND paid_until>now()",
        (uid,),
    ).fetchone()
    shared = []
    symbols, tracked = [], []
    if paid or number is None:
        symbols = signal_markets.symbols_for_groups(groups.load_groups(db, uid))
        tracked = [r[0] for r in db.execute(TRACKING_SQL, (uid,)) if r[1] == "active"]
    if paid:
        shared = [r[0] for r in db.execute(PAID_SIGNALS_SQL, (uid, symbols, tracked))]
    row = db.execute(
        """SELECT s.id,s.symbol,s.side,s.entry,s.stop,s.tp1,s.tp2,s.timeframe,
                  s.reason,s.created_at,l.status FROM signals s
                  LEFT JOIN user_signal_access a ON s.id=a.signal_id AND a.telegram_user_id=%s
                  LEFT JOIN signal_lifecycle l ON s.id=l.signal_id
                  WHERE (a.telegram_user_id IS NOT NULL OR s.id=ANY(%s))
                  AND (s.id=%s OR (%s::bigint IS NULL AND l.status IN ('waiting_entry','active','tp1_reached')
                       AND (s.symbol=ANY(%s) OR s.id=ANY(%s))))
                  AND s.source NOT IN ('spike','smc','scalp') AND UPPER(s.symbol) ~ '(_USDT|/USDT)(:USDT)?$'
                  ORDER BY s.id DESC LIMIT 1""",
        (uid, shared, number, number, symbols, tracked),
    ).fetchone()
    if row:
        return dict(
            id=row[0],
            symbol=row[1],
            side=row[2],
            entry=risk.num(row[3]),
            stop=risk.num(row[4]),
            tp1=risk.num(row[5]),
            tp2=risk.num(row[6]),
            interval=row[7],
            reason=(row[8] or "")[:300],
            time=row[9].isoformat(),
            status=row[10],
        )


def dashboard(
    db, uid, p, days=30, pause=12, focus=None, number=None, need_signal=False
):
    now = int(time.time())
    after = now - days * market.DAY
    data = store.cache(db, "market", market.H + 300) or {}
    fresh = {k: v for k, v in data.items() if v["at"] <= now < v["at"] + market.H}
    for coin, point in (store.cache(db, "intraday", 1100) or {}).items():
        if coin in fresh and point["at"] <= now < point["at"] + 900:
            fresh[coin]["intraday"] = {k: v for k, v in point.items() if k != "closes"}
    events, failures = sources(db)
    profile = db.execute(
        "SELECT risk_pct,language FROM user_profiles WHERE telegram_user_id=%s", (uid,)
    ).fetchone()
    per = float(profile[0]) if profile else None
    connected = bool(
        db.execute(
            "SELECT 1 FROM bingx_accounts WHERE telegram_user_id=%s", (uid,)
        ).fetchone()
    )
    capabilities = store.cache(db, "capabilities", 300) or {}
    active = p and p.account and connected
    watch = p.watch.upper().replace(",", " ").split() if p else []
    result = dict(
        now=now,
        connected=connected,
        active=bool(active),
        per_trade=per,
        days=days,
        language=profile[1] if profile else "ru",
        market=market.public(fresh),
        capabilities=capabilities,
        feed_errors=failures,
        alert={},
        portfolio=None,
        usdc_positions=None,
        journal=None,
        journal_usdc=None,
        usdc_history_error=False,
    )
    if p and need_signal:
        result["signal"] = signal(db, uid, number)
    if active:
        row = db.execute(
            """SELECT snapshot,as_of,failed_since,history_at,history_from,history_error
            FROM advisor_accounts WHERE uid=%s""",
            (uid,),
        ).fetchone()
        if row:
            snap, at, failed, updated, since, error = row
            ok = at and not failed and now - at.timestamp() <= 180
            result.update(
                account_at=int(at.timestamp()) if at else None,
                history_error=bool(error),
                portfolio=snap if ok else None,
                usdc_positions=snap.get("usdc_positions") if ok else None,
                status="ready" if ok else "stale" if at or failed else "pending",
            )
            limits = None
            if ok:
                watch.extend(x["coin"] for x in snap["positions"])
            if updated:
                flows = broker.activity(
                    db, uid, "flow", min(after, now - 8 * market.DAY)
                )
                trades = broker.activity(db, uid, "trade", after, include_ref=True)
                movements = [x for x in flows if x["ts"] >= after]
                report = journal.analyze(
                    trades, movements, p.zone, now, data, events, pause, focus
                )
                report.update(
                    since=max(after, int(since.timestamp())),
                    updated=int(updated.timestamp()),
                    partial=error
                    or since.timestamp() > after + 180
                    or now - updated.timestamp() > 600,
                    focus=focus,
                )
                result["journal"] = report
                if ok and not error and now - updated.timestamp() < 600:
                    limits = journal.losses(
                        flows, snap["balance"], p.zone, now, since.timestamp()
                    )
            if ok:
                result["alert"] = risk.risks(snap, p, fresh, per, limits)
                result["losses"] = limits
        usdc = db.execute(
            "SELECT history_at,history_from,history_error FROM advisor_usdc_history WHERE uid=%s",
            (uid,),
        ).fetchone()
        if usdc:
            updated, since, error = usdc
            result["usdc_history_error"] = error
            if updated:
                report = journal.analyze(
                    broker.activity(db, uid, "trade", after, "USDC", include_ref=True),
                    broker.activity(db, uid, "flow", after, "USDC"),
                    p.zone,
                    now,
                    data,
                    events,
                    pause,
                    focus,
                )
                report.update(
                    since=max(after, int(since.timestamp())),
                    updated=int(updated.timestamp()),
                    partial=error
                    or since.timestamp() > after + 180
                    or now - updated.timestamp() > 600,
                    focus=focus,
                    currency="USDC",
                )
                result["journal_usdc"] = report
        result["trading_currencies"] = [
            value
            for (value,) in db.execute(
                """SELECT DISTINCT COALESCE(fields->>'currency','USDT')
                   FROM advisor_records WHERE uid=%s AND category='trade' AND ts>=%s
                   AND COALESCE(fields->>'currency','USDT') IN ('USDT','USDC') ORDER BY 1""",
                (uid, now - 30 * market.DAY),
            )
        ]
    result["news"] = feeds.select(events, now, [focus] if focus else watch)
    return result
