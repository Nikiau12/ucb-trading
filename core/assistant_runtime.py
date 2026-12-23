"""Background workers for UCB. No second Telegram poller or trading process."""

import asyncio
import gzip
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial

import aiohttp
import requests
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import InlineKeyboardButton as Button
from aiogram.types import InlineKeyboardMarkup
from psycopg_pool import ConnectionPool

from miniapp.advisor import (
    alerts,
    briefing,
    broker,
    dialogue,
    feeds,
    market,
    memory,
    store,
)
from trading import advisor_signal_media, advisor_signal_shadow

from .assistant import connect, in_db

log = logging.getLogger("ucb.assistant")


def maintain():
    with connect() as db:
        store.put_cache(
            db,
            "capabilities",
            {
                "openai": dialogue.models(),
                "newsapi": bool(os.getenv("NEWSAPI_AI_KEY")),
                "trade_review": True,
            },
        )
        store.purge(db)
        try:
            memory.review_pending(db)
        except Exception as exc:
            log.warning("portrait review deferred: %s", type(exc).__name__)
        return bool(db.execute("SELECT 1 FROM advisor_profiles LIMIT 1").fetchone())


def refresh_market(s):
    with connect() as db:
        data = store.cache(db, "market", market.H * 3) or {}
    for coin in market.COINS:
        if data.get(coin, {}).get("at") == int(time.time()) // market.H * market.H:
            continue
        try:
            result = market.evaluate(
                s.snap.futures_kline(coin + "_USDT", "4h", 1000)["data"]
            )
            if result:
                data[coin] = result
                with connect() as db:
                    store.put_cache(db, "market", data)
            time.sleep(1)
        except Exception as e:
            log.warning("market unavailable %s %s", coin, type(e).__name__)


def refresh_news():
    with connect() as db:
        if store.cache(db, "news", 900) is not None:
            return
    items = []
    failed = []
    for name in list(feeds.SOURCES) + (
        ["NewsAPI.ai"] if os.getenv("NEWSAPI_AI_KEY") else []
    ):
        try:
            items.extend(feeds.load(name))
        except Exception as e:
            failed.append(name)
            log.warning("source unavailable %s %s", name, type(e).__name__)
    with connect() as db:
        store.put_cache(db, "news", dict(items=items, failed=failed))
        refresh_bea = store.cache(db, "briefing_bea", 7200) is None
    if refresh_bea:
        try:
            calendar = briefing.bea_calendar()
            with connect() as db:
                store.put_cache(db, "briefing_bea", calendar)
        except (KeyError, TypeError, ValueError, requests.RequestException) as exc:
            log.warning("morning calendar unavailable %s", type(exc).__name__)


def refresh_intraday(s):
    with connect() as db:
        data = store.cache(db, "intraday", 1800) or {}
    for coin in market.COINS:
        now = int(time.time())
        if data.get(coin, {}).get("at") == now // 900 * 900:
            continue
        try:
            rows = s.snap.futures_kline(coin + "_USDT", "15m", 400)["data"]
            item = market.intraday(rows, now)
            if item:
                data[coin] = item
                with connect() as db:
                    store.put_cache(db, "intraday", data)
        except Exception as e:
            log.warning("intraday unavailable %s %s", coin, type(e).__name__)
        time.sleep(1.5)


def sync_one(uid):
    try:
        broker.update_account(connect, uid)
    except Exception as e:
        log.warning("account sync unavailable %s", type(e).__name__)
        with connect() as db:
            db.execute(
                """UPDATE advisor_accounts SET failed_since=COALESCE(failed_since,now()),
                         next_sync=now()+interval '75 seconds' WHERE uid=%s""",
                (uid,),
            )


def due_accounts(db):
    return [
        r[0]
        for r in db.execute("""UPDATE advisor_accounts SET dirty=false,
      next_sync=now()+interval '4 minutes' WHERE uid IN (
        SELECT uid FROM advisor_accounts WHERE next_sync<=now() ORDER BY next_sync
        FOR UPDATE SKIP LOCKED LIMIT 6) RETURNING uid""")
    ]


def targets(db):
    return [
        r[0]
        for r in db.execute("""SELECT uid FROM advisor_profiles WHERE
         prefs->>'reports'='true' OR prefs->>'critical'='true' OR prefs->>'important'='true' OR prefs->>'behavior'='true'""")
    ]


def deliverable(db, morning=False):
    # One sender per bot process. Lease an outbound answer before the network call.
    a = (
        None
        if morning
        else db.execute("""UPDATE advisor_turns SET send_after=now()+interval '60 seconds',attempts=attempts+1
        WHERE id=(SELECT t.id FROM advisor_turns t WHERE origin IN ('telegram','voice') AND finished_at IS NOT NULL
        AND delivered_at IS NULL AND finished_at>now()-interval '10 minutes' AND attempts<3 AND send_after<=now()
        AND NOT EXISTS (SELECT 1 FROM advisor_turns older WHERE older.uid=t.uid AND older.id<t.id
            AND older.origin IN ('telegram','voice') AND older.delivered_at IS NULL
            AND older.finished_at>now()-interval '10 minutes' AND older.attempts<3)
        ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1)
        RETURNING id,uid,answer,kind,origin,question""").fetchone()
    )
    if a:
        return a
    row = db.execute(
        """UPDATE advisor_events SET attempts=attempts+1,next_try=now()+interval '60 seconds'
        WHERE id=(SELECT id FROM advisor_events WHERE sent IS NULL AND expires>now() AND attempts<3
        AND next_try<=now() AND (morning_context IS NOT NULL)=%s
        ORDER BY (kind='critical') DESC,id FOR UPDATE SKIP LOCKED LIMIT 1)
        RETURNING id,uid,body,kind,morning_context""",
        (morning,),
    ).fetchone()
    if row:
        p, _ = store.profile(db, row[1])
        if p and alerts.allowed(p, row[3], dialogue.journal.stamp(time.time(), p.zone)):
            return (*row[:4], "event", row[4])


def can_deliver(db, uid, ident, event):
    if not store.enabled():
        return False
    if event:
        row = db.execute(
            "SELECT kind FROM advisor_events WHERE id=%s AND uid=%s AND expires>now() AND sent IS NULL",
            (ident, uid),
        ).fetchone()
        p, _ = store.profile(db, uid)
        return bool(
            p
            and row
            and alerts.allowed(p, row[0], dialogue.journal.stamp(time.time(), p.zone))
        )
    return bool(
        db.execute(
            "SELECT 1 FROM advisor_turns WHERE id=%s AND uid=%s AND delivered_at IS NULL",
            (ident, uid),
        ).fetchone()
    )


async def route_update(s, row, run):
    ident, uid, body, kind, origin, q = row
    if str(uid) in s.notifier.paused_users:
        return
    if not await run(in_db, can_deliver, uid, ident, origin == "event"):
        return
    if origin == "event" and q:
        body = await morning_body(run, ident, uid, body, q)
        if not await run(in_db, can_deliver, uid, ident, True):
            return
    markup = None
    if (kind or "").startswith("memory|"):
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [Button(text="Заменить заметку", callback_data="ua:note" + str(ident))]
            ]
        )
    if origin == "voice":
        body = "Распознано · " + q[:180] + "\n\n" + body
    try:
        await s.bot_instance.send_message(
            chat_id=uid,
            text=body[:4000],
            reply_markup=markup,
            disable_web_page_preview=True,
        )
    except TelegramForbiddenError:
        await s.notifier.set_delivery_pause(uid, "forbidden")
        return
    statement = (
        "UPDATE advisor_events SET sent=now(),body='',morning_context=NULL WHERE id=%s AND uid=%s"
        if origin == "event"
        else "UPDATE advisor_turns SET delivered_at=now() WHERE id=%s AND uid=%s"
    )
    await run(in_db, lambda db: db.execute(statement, (ident, uid)))


async def morning_body(run, ident, uid, fallback, context):
    def can_enrich(db):
        p, _ = store.profile(db, uid)
        return bool(
            p
            and p.external
            and dialogue.models()
            and store.meter(db, uid, "llm", 1, 60)
            and store.meter(
                db, 0, "llm", 1, int(os.getenv("UCB_DAILY_AI_UNITS", "300"))
            )
        )

    body = fallback
    if await run(in_db, can_enrich):
        try:
            body = await run(briefing.enrich, context)
        except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
            log.warning("morning explanation unavailable %s", type(exc).__name__)

    def save(db):
        p, _ = store.profile(db, uid, True)
        final = body if p and p.external else fallback
        db.execute(
            """UPDATE advisor_events SET body=%s,morning_context=NULL
            WHERE id=%s AND uid=%s AND sent IS NULL AND expires>now()""",
            (final, ident, uid),
        )
        return final

    return await run(in_db, save)


def wake(db, uid, epoch):
    db.execute(
        """UPDATE advisor_accounts SET dirty=true,next_sync=LEAST(next_sync,now()+interval '2 seconds')
         WHERE uid=%s AND EXISTS(SELECT 1 FROM advisor_profiles WHERE uid=%s AND epoch=%s)""",
        (uid, uid, epoch),
    )


async def listen(uid, epoch, run):
    auth = await run(in_db, broker.credentials, uid)
    if not auth or auth[2] != epoch:
        return
    # Authorize a read stream only. REST reconciles events and gaps on every reconnect.
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=12)
    ) as session:
        headers = {"X-BX-APIKEY": auth[0], "X-SOURCE-KEY": "BX-AI-SKILL"}
        url = "https://open-api.bingx.com/openApi/user/auth/userDataStream"
        async with session.post(url, headers=headers, allow_redirects=False) as res:
            if res.status != 200:
                return
            data = await res.json()
            key = data.get("listenKey") or (data.get("data") or {}).get("listenKey")
            if not key:
                return
        async with session.ws_connect(
            "wss://open-api-swap.bingx.com/swap-market",
            params={"listenKey": key},
            max_msg_size=1024 * 1024,
            heartbeat=40,
        ) as ws:
            await run(in_db, wake, uid, epoch)
            renewed = time.monotonic()
            dirty_at = 0
            while True:
                msg = await ws.receive(timeout=85)
                if msg.type == aiohttp.WSMsgType.BINARY:
                    txt = gzip.decompress(msg.data).decode()
                elif msg.type == aiohttp.WSMsgType.TEXT:
                    txt = msg.data
                else:
                    break
                if txt == "Ping":
                    await ws.send_str("Pong")
                else:
                    event = json.loads(txt)
                    if event.get("e") == "listenKeyExpired":
                        break
                    if (
                        event.get("e")
                        in ("ACCOUNT_UPDATE", "ORDER_TRADE_UPDATE", "TRADE_UPDATE")
                        and time.monotonic() - dirty_at > 2
                    ):
                        await run(in_db, wake, uid, epoch)
                        dirty_at = time.monotonic()
                if time.monotonic() - renewed > 1700:
                    async with session.put(
                        url,
                        headers=headers,
                        params={"listenKey": key},
                        allow_redirects=False,
                    ) as response:
                        if response.status != 200:
                            break
                    renewed = time.monotonic()


async def serve(s):
    # Bound sockets shared by all consumers, with no connection held during inference.
    db_pool = ConnectionPool(
        os.environ["DATABASE_URL"],
        min_size=1,
        max_size=5,
        timeout=5,
        kwargs={"connect_timeout": 4},
        open=False,
    )
    db_pool.open()

    def pooled(fn, *args):
        with db_pool.connection() as db:
            return fn(db, *args)

    pool = ThreadPoolExecutor(max_workers=12, thread_name_prefix="advisor")
    loop = asyncio.get_running_loop()

    async def run(fn, *args):
        if fn is in_db:
            fn = pooled
        return await loop.run_in_executor(pool, partial(fn, *args))

    active = False
    streams = {}

    async def housekeeping():
        nonlocal active
        active = await run(maintain)
        if active and os.getenv("UCB_STREAMS", "1") == "1":
            mapping = await run(
                in_db,
                lambda db: dict(
                    db.execute("""SELECT uid,epoch FROM advisor_profiles
                JOIN advisor_accounts USING(uid) ORDER BY uid LIMIT 180""").fetchall()
                ),
            )
        else:
            mapping = {}
        for uid, (epoch, task) in list(streams.items()):
            if task.done() or mapping.get(uid) != epoch:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                streams.pop(uid)
        for uid, epoch in mapping.items():
            if uid not in streams:
                streams[uid] = (epoch, asyncio.create_task(listen(uid, epoch, run)))
                await asyncio.sleep(0.2)

    async def conversations():
        job = await run(in_db, store.claim)
        if job:
            try:
                await run(dialogue.respond, connect, job)
            except Exception as exc:
                log.warning("turn unavailable %s", type(exc).__name__)
                await run(
                    in_db,
                    lambda db: db.execute(
                        """UPDATE advisor_turns SET answer='Сводка временно недоступна. Повтори запрос позже.',
                    finished_at=now(),model='UCB' WHERE id=%s AND finished_at IS NULL""",
                        (job[0],),
                    ),
                )
            return True

    async def sender():
        row = await run(in_db, deliverable)
        if row:
            await route_update(s, row, run)
            return True

    async def morning_sender():
        row = await run(in_db, deliverable, True)
        if row:
            await route_update(s, row, run)
            return True

    async def accounts():
        users = await run(in_db, due_accounts)
        await asyncio.gather(*(run(sync_one, u) for u in users))
        return len(users) == 6

    async def triggers():
        for uid in await run(in_db, targets):
            try:
                await run(in_db, alerts.evaluate, uid)
            except Exception as e:
                log.warning("alert evaluation unavailable %s", type(e).__name__)

    async def background(fn, delay):
        while True:
            again = False
            try:
                again = await fn()
            except Exception as e:
                log.warning(
                    "assistant loop %s unavailable %s", fn.__name__, type(e).__name__
                )
            await asyncio.sleep(0.1 if again else delay)

    async def quotes():
        await run(refresh_market, s)
        await run(refresh_intraday, s)

    last_shadow_report = 0.0

    async def review_signals():
        nonlocal last_shadow_report
        configured = dialogue.models()
        try:
            result = await run(advisor_signal_shadow.step, connect) if configured else None
        except Exception as exc:
            result = {"decision": "unavailable", "reason": type(exc).__name__}
        if result is not None or time.monotonic() - last_shadow_report >= 60:
            last_shadow_report = time.monotonic()
            details = {"model": advisor_signal_shadow.MODEL, "configured": configured}
            if result is not None:
                details.update(result)
            await run(partial(
                s.st.record_runtime_health,
                "advisor_signal_shadow",
                success=configured and details.get("decision") != "unavailable",
                details=details,
            ))

    async def refresh_shadow_media():
        result = await run(advisor_signal_media.refresh, connect)
        if result:
            await run(partial(
                s.st.record_runtime_health,
                "advisor_signal_media",
                success=result["error"] is None,
                details=result,
            ))

    async def compare_media():
        if dialogue.models():
            await run(advisor_signal_media.compare_next, connect, advisor_signal_shadow.review)

    tasks = [
        asyncio.create_task(background(fn, seconds))
        for fn, seconds in [
            (housekeeping, 30),
            (conversations, 1),
            (conversations, 1.3),
            (sender, 1),
            (morning_sender, 2),
            (accounts, 4),
            (triggers, 40),
            (quotes, 120),
            (lambda: run(refresh_news), 960),
        ]
    ]
    if advisor_signal_shadow.enabled():
        tasks.append(asyncio.create_task(background(review_signals, 10)))
        if advisor_signal_media.enabled():
            tasks.append(asyncio.create_task(background(refresh_shadow_media, 12)))
            tasks.append(asyncio.create_task(background(compare_media, 10)))
    try:
        await asyncio.gather(*tasks)
    finally:
        pending = tasks + [t for _, t in streams.values()]
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        pool.shutdown(wait=False, cancel_futures=True)
        await asyncio.to_thread(db_pool.close)
