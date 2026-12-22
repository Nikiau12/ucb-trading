"""Bounded account reads. Never place, edit or cancel an exchange order."""

import re
import time
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from . import memory, store
from .market import DAY, at_entry
from .risk import num, portfolio

try:
    from ..bingx_account import (
        AccountUnavailable,
        BingxAccountClient,
        decrypt_credentials,
    )
except ImportError:
    from bingx_account import (
        AccountUnavailable,
        BingxAccountClient,
        decrypt_credentials,
    )

BAL = "/openApi/swap/v3/user/balance"
POS = "/openApi/swap/v2/user/positions"
ORD = "/openApi/swap/v2/trade/openOrders"
CASH = "/openApi/swap/v2/user/income"
TRADES = "/openApi/swap/v1/trade/positionHistory"
FILLS = "/openApi/swap/v2/trade/allFillOrders"


class Reader(BingxAccountClient):
    PATHS = BingxAccountClient.PATHS | {CASH, TRADES, FILLS}


def rows(raw, key):
    if isinstance(raw, dict):
        aliases = {
            "fill_orders": ("fillOrders", "fills"),
            "positionHistory": ("positions", "positionHistoryList"),
        }
        raw = next(
            (
                raw[k]
                for k in (key, *aliases.get(key, ()), "list")
                if isinstance(raw.get(k), list)
            ),
            None,
        )
    if not isinstance(raw, list) or not all(isinstance(r, dict) for r in raw):
        raise AccountUnavailable("format")
    return raw


def snapshot(client):
    wallet = next(
        x for x in rows(client.get(BAL), "balance") if x.get("asset") == "USDT"
    )
    positions = rows(client.get(POS, currency="USDT"), "positions")
    try:
        orders = rows(client.get(ORD), "orders") if positions else []
    except AccountUnavailable:
        orders = None
    result = portfolio(wallet, positions, orders)
    try:
        result["usdc_positions"] = usdc_positions(client)
    except (AccountUnavailable, ValueError, TypeError):
        result["usdc_positions"] = None
    return result


def usdc_positions(client):
    positions = []
    for raw in rows(client.get(POS, currency="USDC"), "positions"):
        symbol = raw.get("symbol", "")
        if not isinstance(symbol, str) or not symbol:
            raise AccountUnavailable("position symbol")
        if not re.fullmatch(r"[A-Z0-9]{1,25}-USDC", symbol):
            continue
        if raw.get("currency") not in (None, "", "USDC"):
            raise AccountUnavailable("settlement currency")
        quantity = num(raw.get("positionAmt"))
        if quantity is None:
            raise AccountUnavailable("position size")
        if quantity == 0:
            continue
        side = raw.get("positionSide")
        if side == "BOTH":
            side = "LONG" if quantity > 0 else "SHORT"
        if side not in ("LONG", "SHORT"):
            raise AccountUnavailable("position side")
        positions.append(
            dict(
                symbol=symbol,
                coin=symbol.removesuffix("-USDC"),
                currency="USDC",
                side=side,
                qty=abs(quantity),
                entry=num(raw.get("avgPrice")),
                unreal=num(raw.get("unrealizedProfit")),
            )
        )
    return positions


def windowed(client, path, start, end, symbol="", depth=0, *, currency="USDT"):
    if depth > 12:
        raise AccountUnavailable("incomplete")
    if path == CASH:
        params = {"currency": currency} if currency != "USDT" else {}
        raw = client.get(path, startTime=start, endTime=end, limit=1000, **params)
        # BingX returns code=0, data=null for an empty income interval.
        # get() rejects HTTP/API errors and missing data before this point.
        if raw is None:
            return
        data = rows(raw, "income")
        full = len(data) >= 1000
    else:
        data = rows(
            client.get(
                path,
                startTs=start,
                endTs=end,
                symbol=symbol,
                tradingUnit="COIN",
                currency=currency,
            ),
            "fill_orders",
        )
        full = len(data) >= 100
    if full:
        if end <= start:
            raise AccountUnavailable("overflow")
        mid = (start + end) // 2
        yield from windowed(
            client, path, start, mid, symbol, depth + 1, currency=currency
        )
        yield from windowed(
            client, path, mid + 1, end, symbol, depth + 1, currency=currency
        )
    else:
        yield from data


def history(client, start, end, active=(), *, currency="USDT"):
    out = {}
    suffix = "-" + currency
    symbols = {p["coin"] + suffix for p in active} if end - start > DAY else set()
    extra = {"currency": currency} if currency != "USDT" else {}
    t = start * 1000
    until = end * 1000
    while t < until:
        stop = min(t + 6 * DAY * 1000 - 1, until)
        for x in windowed(client, CASH, t, stop, currency=currency):
            if x.get("asset") != currency:
                continue
            sym = x.get("symbol", "") or ""
            if re.fullmatch(r"[A-Z0-9]{1,25}" + suffix, sym):
                symbols.add(sym)
            ts = int(x["time"]) // 1000
            ref = f"{x['tranId']}-{x['incomeType']}-{x.get('tradeId', '')}-{sym}"
            if extra:
                ref = f"{currency}-{ref}"
            if num(x["income"]) is None:
                raise ValueError("income")
            out["flow", ref] = dict(
                ts=ts,
                coin=sym.removesuffix(suffix),
                amount=num(x["income"]),
                type=x["incomeType"],
                **extra,
            )
        t = stop + 1
    complete = True
    for sym in sorted(symbols):
        try:
            for i in range(50):
                group = rows(
                    client.get(
                        TRADES,
                        symbol=sym,
                        currency=currency,
                        startTs=start * 1000,
                        endTs=until,
                        pageIndex=i,
                        pageSize=100,
                    ),
                    "positionHistory",
                )
                for x in group:
                    if x.get("symbol") != sym or x.get("positionSide") not in (
                        "LONG",
                        "SHORT",
                    ):
                        complete = False
                        continue
                    net = num(x.get("netProfit"))
                    opened = int(x["openTime"]) // 1000
                    closed = int(x.get("closeTime") or x["updateTime"]) // 1000
                    if not 0 < opened <= closed or net is None:
                        complete = False
                        continue
                    qty = num(x.get("closePositionAmt"))
                    entry = num(x.get("avgPrice", x.get("avgOpenPrice")))
                    ref = str(x["positionId"])
                    out["trade", sym + ref] = dict(
                        id=ref,
                        ts=closed,
                        opened=opened,
                        closed=closed,
                        coin=sym[:-5],
                        side=x["positionSide"],
                        entry=entry,
                        exit=num(x.get("avgClosePrice")),
                        net=net,
                        size=abs(qty * entry) if qty and entry else None,
                        leverage=num(x.get("leverage")),
                        **({"symbol": sym, **extra} if extra else {}),
                    )
                if len(group) < 100:
                    break
            else:
                complete = False
            # The diary uses closed positions and cash movements. Keep the
            # existing USDT executions feed separate from the new USDC journal.
            if currency == "USDC":
                continue
            t = start * 1000
            while t < until:
                stop = min(t + 6 * DAY * 1000 - 1, until)
                for x in windowed(client, FILLS, t, stop, sym):
                    out["fill", sym + str(x["tradeId"])] = dict(
                        ts=int(x["time"]) // 1000,
                        coin=sym[:-5],
                        order=str(x["orderId"]),
                        side=x["side"],
                        price=num(x["price"]),
                        qty=num(x.get("qty", x.get("quantity"))),
                        fee=num(x.get("fee")),
                        pnl=num(x.get("realizedPnl")),
                    )
                t = stop + 1
        except (KeyError, IndexError, ValueError, TypeError, AccountUnavailable):
            complete = False
    return out, complete


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc)


def credentials(db, uid):
    result = db.execute(
        """SELECT b.credentials,a.epoch,extract(epoch from s.history_at)::bigint
        FROM bingx_accounts b JOIN advisor_profiles a ON b.telegram_user_id=a.uid
        JOIN advisor_accounts s ON s.uid=a.uid WHERE a.uid=%s""",
        (uid,),
    ).fetchone()
    if not result:
        return None
    return (*decrypt_credentials(uid, result[0]), result[1], result[2])


def write_records(db, uid, records):
    if not records:
        return
    with db.cursor() as cur:
        cur.executemany(
            """INSERT INTO advisor_records(uid,category,ref,ts,fields) VALUES(%s,%s,%s,%s,%s)
            ON CONFLICT(uid,category,ref) DO UPDATE SET fields=EXCLUDED.fields,ts=EXCLUDED.ts""",
            [(uid, k, r, x["ts"], Jsonb(x)) for (k, r), x in records.items()],
        )


def activity(db, uid, cat, after, currency="USDT", *, include_ref=False):
    return [
        dict(fields, review_ref=ref) if include_ref else fields
        for ref, fields in db.execute(
            """SELECT ref,fields FROM advisor_records WHERE uid=%s AND
       category=%s AND ts>=%s AND COALESCE(fields->>'currency','USDT')=%s
       ORDER BY ts,ref""",
            (uid, cat, int(after), currency),
        ).fetchall()
    ]


def update_account(connect, uid):
    with connect() as db:
        auth = credentials(db, uid)
        retry = db.execute(
            "SELECT retry_from,retry_at FROM advisor_accounts WHERE uid=%s", (uid,)
        ).fetchone()
    if not auth:
        return
    key, secret, epoch, last = auth
    reader = Reader(key, secret)
    t = int(time.time())
    snap = snapshot(reader)
    with connect() as db:
        p, ver = store.profile(db, uid, True)
        if epoch != ver or not p.account:
            return
        db.execute(
            """UPDATE advisor_accounts SET snapshot=%s,as_of=%s,failed_since=NULL,
                   next_sync=CASE WHEN dirty THEN now() ELSE now()+interval '90 seconds' END WHERE uid=%s""",
            (Jsonb(snap), utc(t), uid),
        )
        per = float(
            db.execute(
                "SELECT risk_pct FROM user_profiles WHERE telegram_user_id=%s", (uid,)
            ).fetchone()[0]
        )
        for row in snap["positions"]:
            if not row["position"]:
                continue
            info = dict(
                initial=row["protection"],
                over=row["risk_pct"] is not None and row["risk_pct"] > per,
                initial_stop=row["stop"],
                balance=snap["balance"],
                first=t,
            )
            db.execute(
                """INSERT INTO advisor_records(uid,category,ref,ts,fields)
               VALUES(%s,'first',%s,%s,%s) ON CONFLICT DO NOTHING""",
                (uid, row["position"], t, Jsonb(info)),
            )
        write_records(
            db,
            uid,
            {
                ("equity", str(t // 900)): dict(
                    ts=t, balance=snap["balance"], equity=snap["equity"]
                )
            },
        )
    sync_usdc_history(connect, reader, uid, epoch, t, snap.get("usdc_positions") or ())
    retry_from, retry_at = retry or (None, None)
    retrying = retry_from and retry_at and retry_at <= utc(t)
    if last and t - last < 120 and not retrying:
        return
    start = max(
        t - 90 * DAY,
        int(retry_from.timestamp())
        if retrying
        else last - 900
        if last
        else t - 30 * DAY,
    )
    try:
        records, complete = history(reader, start, t, snap["positions"])
    except (AccountUnavailable, TypeError, ValueError, KeyError):
        with connect() as db:
            db.execute(
                """UPDATE advisor_accounts SET history_error=true WHERE uid=%s AND EXISTS
                (SELECT 1 FROM advisor_profiles WHERE uid=%s AND epoch=%s)""",
                (uid, uid, epoch),
            )
        return
    with connect() as db:
        p, ver = store.profile(db, uid, True)
        if epoch != ver or not p.account:
            return
        market = store.cache(db, "market", 86400) or {}
        linked = {
            str(r[0]): r[1]
            for r in db.execute(
                """SELECT position_id,signal_id FROM user_trade_tracking
                  WHERE telegram_user_id=%s AND position_id IS NOT NULL""",
                (uid,),
            )
        }
        for (category, _), row in records.items():
            if category != "trade":
                continue
            row["phase"] = at_entry(market, row["coin"], row["opened"])
            if row["id"] in linked:
                row["source"] = "UCB · связь с позицией"
                row["signal"] = linked[row["id"]]
            first = db.execute(
                "SELECT fields FROM advisor_records WHERE uid=%s AND category='first' AND ref=%s",
                (uid, row["id"]),
            ).fetchone()
            if first and row["opened"] <= first[0]["first"] <= row["closed"]:
                row.update(first[0])
        write_records(db, uid, records)
        if retrying or not retry_from:
            retry_from, retry_at = (
                (None, None) if complete else (utc(start), utc(t + 3600))
            )
        db.execute(
            """UPDATE advisor_accounts SET history_at=%s,history_from=COALESCE(history_from,%s),
          history_error=%s, retry_from=%s,retry_at=%s WHERE uid=%s AND (history_at IS NULL OR history_at<=%s)""",
            (
                utc(t),
                utc(start),
                retry_from is not None,
                retry_from,
                retry_at,
                uid,
                utc(t),
            ),
        )
        if memory.enabled(p) and (
            not last or retrying or any(k == "trade" for k, _ in records)
        ):
            memory.learn_safely(db, uid)


def sync_usdc_history(connect, reader, uid, epoch, now, active=()):
    with connect() as db:
        row = db.execute(
            """SELECT history_at,retry_from,retry_at
               FROM advisor_usdc_history WHERE uid=%s""",
            (uid,),
        ).fetchone()
    last, retry_from, retry_at = row or (None, None, None)
    at = utc(now)
    if retry_at and retry_at > at:
        return
    if last and now - last.timestamp() < 120 and retry_from is None:
        return
    start = max(
        now - 90 * DAY,
        int(retry_from.timestamp())
        if retry_from
        else int(last.timestamp()) - 900
        if last
        else now - 30 * DAY,
    )
    try:
        records, complete = history(reader, start, now, active, currency="USDC")
    except (AccountUnavailable, TypeError, ValueError, KeyError):
        records, complete = {}, False
    with connect() as db:
        p, ver = store.profile(db, uid, True)
        if epoch != ver or not p.account:
            return
        current = db.execute(
            "SELECT history_at,retry_from,retry_at FROM advisor_usdc_history WHERE uid=%s",
            (uid,),
        ).fetchone()
        if current != row:
            return
        market = store.cache(db, "market", 86400) or {}
        for (category, _), record in records.items():
            if category == "trade":
                record["phase"] = at_entry(market, record["coin"], record["opened"])
        write_records(db, uid, records)
        db.execute(
            """INSERT INTO advisor_usdc_history(uid,history_at,history_from,history_error,retry_from,retry_at)
               VALUES(%s,%s,%s,%s,%s,%s)
               ON CONFLICT(uid) DO UPDATE SET
               history_at=COALESCE(EXCLUDED.history_at,advisor_usdc_history.history_at),
               history_from=LEAST(EXCLUDED.history_from,advisor_usdc_history.history_from),
               history_error=EXCLUDED.history_error,retry_from=EXCLUDED.retry_from,retry_at=EXCLUDED.retry_at""",
            (
                uid,
                at if complete or records else None,
                utc(start) if complete or records else None,
                not complete,
                None if complete else utc(start),
                None if complete else utc(now + 3600),
            ),
        )
