"""Shared transaction boundaries. Telegram and the Mini App derive uid from authenticated updates."""

import os
import re
from datetime import datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import memory


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    external: bool = False
    account: bool = False
    memory: bool = True
    long_memory: bool = False
    voice: bool = False
    style: Literal["short", "detail"] = "short"
    experience: str = Field("", max_length=60)
    trading: str = Field("", max_length=80)
    watch: str = Field("", max_length=75)
    goal: str = Field("", max_length=300)
    note: str = Field("", max_length=600)
    zone: str = Field("UTC", max_length=60)
    total: float | None = Field(None, gt=0, le=100)
    daily: float | None = Field(None, gt=0, le=100)
    weekly: float | None = Field(None, gt=0, le=100)
    max_open: int | None = Field(None, gt=0, le=200)
    liquidation: float | None = Field(None, gt=0, le=100)
    critical: bool = False
    overnight: bool = False
    important: bool = False
    behavior: bool = False
    reports: bool = False
    morning: int = Field(9, ge=0, le=23)
    evening: int = Field(21, ge=0, le=23)
    quiet_start: int = Field(23, ge=0, le=23)
    quiet_end: int = Field(8, ge=0, le=23)
    frequency: Literal["minimal", "normal", "active"] = "normal"

    @field_validator("zone")
    @classmethod
    def validate_zone(cls, v):
        try:
            ZoneInfo(v)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Unknown timezone") from None
        return v

    @field_validator("goal", "note", "experience", "trading", "watch")
    @classmethod
    def safe_value(cls, v):
        if sensitive(v):
            raise ValueError("No credentials in memory")
        return v


def sensitive(text):
    return bool(
        re.search(
            r"(?i)(?:sk-[a-z0-9_-]{12,}|[0-9]{7,}:[a-z0-9_-]{24,}|[a-z0-9_-]{38,}|(?:api.?key|api.?secret|seed phrase|секретный ключ|сид.фраза)\s*[:=]\s*\S+|\x00)",
            text,
        )
    )


def enabled():
    return os.getenv("UCB_ASSISTANT", "1") == "1"


def profile(db, uid, lock=False):
    row = db.execute(
        """SELECT prefs,epoch FROM advisor_profiles WHERE uid=%s FOR UPDATE"""
        if lock
        else """SELECT prefs,epoch FROM advisor_profiles WHERE uid=%s""",
        (uid,),
    ).fetchone()
    return (Preferences(**row[0]), row[1]) if row else (None, None)


def reset_account(db, uid):
    # Called on disconnect and on replacement, even if the same account is re-linked.
    db.execute(
        "UPDATE advisor_profiles SET epoch=nextval('advisor_epoch'), prefs=prefs || '{\"account\":false}'::jsonb WHERE uid=%s",
        (uid,),
    )
    db.execute("DELETE FROM advisor_accounts WHERE uid=%s", (uid,))
    clear(db, uid)
    db.execute("DELETE FROM advisor_events WHERE uid=%s", (uid,))


def clear(db, uid):
    db.execute("DELETE FROM advisor_turns WHERE uid=%s", (uid,))


def save(db, uid, p, language="ru"):
    if not enabled():
        raise ValueError("disabled")
    db.execute(
        "INSERT INTO user_profiles(telegram_user_id,language) VALUES(%s,%s) ON CONFLICT DO NOTHING",
        (uid, language),
    )
    old, _ = profile(db, uid, True)
    if (
        p.account
        and not db.execute(
            "SELECT 1 FROM bingx_accounts WHERE telegram_user_id=%s", (uid,)
        ).fetchone()
    ):
        raise ValueError("connect")
    if not p.external:
        p.voice = False
    if old and "long_memory" not in p.model_fields_set:
        p.long_memory = old.long_memory
    if not p.memory:
        p.note = ""
        p.long_memory = False
    db.execute(
        """INSERT INTO advisor_profiles(uid,prefs) VALUES(%s,%s) ON CONFLICT(uid) DO UPDATE
        SET prefs=EXCLUDED.prefs,epoch=nextval('advisor_epoch'),updated_at=now()""",
        (uid, Jsonb(p.model_dump())),
    )
    if p.account:
        db.execute(
            "INSERT INTO advisor_accounts(uid) VALUES(%s) ON CONFLICT(uid) DO UPDATE SET next_sync=now(),dirty=true",
            (uid,),
        )
    else:
        db.execute("DELETE FROM advisor_accounts WHERE uid=%s", (uid,))
        if old and old.account:
            db.execute("DELETE FROM advisor_events WHERE uid=%s", (uid,))
    if memory.enabled(old) and not memory.enabled(p):
        memory.erase(db, uid)
    elif memory.enabled(p) and p.account and not (memory.enabled(old) and old.account):
        memory.learn_safely(db, uid)
    if old and (
        not p.memory
        or (old.account and not p.account)
        or (old.external and not p.external)
    ):
        clear(db, uid)
    if old:
        for kind in ("critical", "important", "behavior", "reports"):
            if not getattr(p, kind):
                db.execute(
                    "DELETE FROM advisor_events WHERE uid=%s AND kind=%s AND sent IS NULL",
                    (uid, kind),
                )
        if old.critical != p.critical:
            db.execute(
                "UPDATE advisor_accounts SET conditions='{}' WHERE uid=%s", (uid,)
            )


def forget(db, uid):
    db.execute("DELETE FROM advisor_profiles WHERE uid=%s", (uid,))
    # Keep only the current day's numeric abuse/budget counter until expiry.


def put_cache(db, name, data):
    db.execute(
        """INSERT INTO advisor_cache(name,data) VALUES(%s,%s)
                  ON CONFLICT(name) DO UPDATE SET data=EXCLUDED.data,at=now()""",
        (name, Jsonb(data)),
    )


def cache(db, name, seconds):
    r = db.execute(
        "SELECT data FROM advisor_cache WHERE name=%s AND at>now()-%s*interval '1 second'",
        (name, seconds),
    ).fetchone()
    return r[0] if r else None


def meter(db, uid, kind, units, limit):
    if units > limit or units <= 0:
        return False
    return bool(
        db.execute(
            """INSERT INTO advisor_meter(uid,kind,units) VALUES(%s,%s,%s)
        ON CONFLICT(day,uid,kind) DO UPDATE SET units=advisor_meter.units+EXCLUDED.units
        WHERE advisor_meter.units+EXCLUDED.units<=%s RETURNING units""",
            (uid, kind, units, limit),
        ).fetchone()
    )


def review_trade(db, uid, p, ref):
    if not p.account:
        return None
    return db.execute(
        """SELECT r.fields || CASE WHEN e.fields IS NULL THEN '{}'::jsonb
                                   ELSE jsonb_build_object('entry_risk',e.fields) END,
                  u.risk_pct,COALESCE(u.language,'ru')
        FROM advisor_records r
        JOIN bingx_accounts a ON a.telegram_user_id=r.uid
        LEFT JOIN advisor_records e ON e.uid=r.uid AND e.category='entry_risk' AND e.ref=r.ref
        LEFT JOIN user_profiles u ON u.telegram_user_id=r.uid
        WHERE r.uid=%s AND r.category='trade' AND r.ref=%s""",
        (uid, ref),
    ).fetchone()


def trade_label(trade):
    symbol = trade.get("symbol") or f"{trade['coin']}-{trade.get('currency', 'USDT')}"
    return f"{symbol} {trade['side']}"


def enqueue(db, uid, text, request_id, origin, *, trade_ref=None):
    text = text.strip()
    if not enabled() or (
        trade_ref is None and (not text or len(text) > 2000 or sensitive(text))
    ):
        raise ValueError("invalid")
    p, _ = profile(db, uid, True)
    if not p:
        raise ValueError("consent")
    if memory.enabled(p) and memory.intent(text) == "remember" and memory.unsafe(text):
        raise ValueError("invalid")
    old = db.execute(
        "SELECT id,trade_ref,kind FROM advisor_turns WHERE uid=%s AND request_id=%s",
        (uid, request_id),
    ).fetchone()
    if old:
        original_ref = None if (old[2] or "").startswith("trade_followup|") else old[1]
        if original_ref != trade_ref:
            raise ValueError("request")
        return old[0]
    if trade_ref is not None:
        row = review_trade(db, uid, p, trade_ref)
        if not row:
            raise LookupError("trade")
        trade = row[0]
        closed = datetime.fromtimestamp(trade["closed"], ZoneInfo(p.zone))
        text = f"Разбери сделку {trade_label(trade)} от {closed:%d.%m.%Y %H:%M} с учётом моего риска на сделку."
    count = db.execute(
        """SELECT count(*) FROM advisor_turns WHERE uid=%s AND
        (finished_at IS NULL OR created_at>now()-interval '1 minute')""",
        (uid,),
    ).fetchone()[0]
    if count >= 8 or not meter(db, uid, "ask", 1, 80):
        raise ValueError("quota")
    return db.execute(
        """INSERT INTO advisor_turns(uid,question,request_id,origin,trade_ref)
                         VALUES(%s,%s,%s,%s,%s) RETURNING id""",
        (uid, text, request_id, origin, trade_ref),
    ).fetchone()[0]


def claim(db):
    # One outstanding completion per trader. Reclaim abandoned tasks after a worker restart.
    return db.execute("""WITH pick AS (
        SELECT t.id FROM advisor_turns t WHERE t.finished_at IS NULL AND
        (t.claimed_at IS NULL OR t.claimed_at<now()-interval '2 minutes')
        AND NOT EXISTS (SELECT 1 FROM advisor_turns b WHERE b.uid=t.uid AND b.id<t.id AND b.finished_at IS NULL)
        ORDER BY t.id FOR UPDATE SKIP LOCKED LIMIT 1)
        UPDATE advisor_turns a SET claimed_at=now() FROM pick WHERE a.id=pick.id
        RETURNING a.id,a.uid,a.question,a.origin,a.claimed_at""").fetchone()


def recent(db, uid, limit=10, *, context=False):
    rows = db.execute(
        """SELECT id,question,answer,model,created_at,kind,trade_ref FROM advisor_turns
        WHERE uid=%s AND created_at>now()-interval '30 days'
        AND (NOT %s OR id>(SELECT context_after FROM advisor_profiles WHERE uid=%s))
        ORDER BY id DESC LIMIT %s""",
        (uid, context, uid, limit),
    ).fetchall()
    return [
        dict(
            id=r[0],
            question=r[1],
            answer=r[2],
            model=r[3],
            at=r[4].isoformat(),
            kind=r[5],
            **({"trade_ref": r[6]} if context else {}),
        )
        for r in reversed(rows)
    ]


def purge(db):
    db.execute(
        "DELETE FROM advisor_memory_days WHERE day < floor(extract(epoch FROM now())/86400)-364"
    )
    db.execute("""DELETE FROM advisor_turns t USING advisor_profiles p WHERE t.uid=p.uid AND
       (t.created_at<now()-interval '30 days' OR
        (p.prefs->>'memory'='false' AND t.finished_at<now()-interval '10 minutes'))""")
    db.execute("DELETE FROM advisor_events WHERE created_at<now()-interval '8 days'")
    db.execute(
        "DELETE FROM advisor_records WHERE ts < %s",
        (int(datetime.now(timezone.utc).timestamp()) - 86400 * 93,),
    )
    db.execute("DELETE FROM advisor_meter WHERE day < CURRENT_DATE")
