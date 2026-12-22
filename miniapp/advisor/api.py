"""Signed Mini App requests only. No uid, role, prompt or system auth can be supplied by the client."""

from uuid import UUID

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import memory, store, views


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    text: str = Field(min_length=1, max_length=2000)


class TradeReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    trade_ref: str = Field(min_length=1, max_length=120)


def build(owner, db, limiter):
    api = APIRouter(prefix="/api/assistant")

    def identify(init, action="read", limit=80):
        if not init:
            raise HTTPException(401, "Telegram session required")
        uid = int(owner(init)["id"])
        limiter.check("advisor_" + action, str(uid), limit=limit, window_seconds=60)
        return uid

    @api.get("")
    def home(
        x_telegram_init_data: str = Header(default=""), days: int = 30, coin: str = ""
    ):
        uid = identify(x_telegram_init_data)
        if (
            days not in (1, 7, 30, 90)
            or coin
            and (not coin.isascii() or not coin.isalnum() or len(coin) > 25)
        ):
            raise HTTPException(400, "Invalid selection")
        with db() as conn:
            p, _ = store.profile(conn, uid)
            data = views.dashboard(conn, uid, p, days=days, focus=coin.upper() or None)
            if data["active"]:
                data["coins"] = [
                    r[0]
                    for r in conn.execute(
                        "SELECT DISTINCT fields->>'coin' FROM advisor_records WHERE uid=%s AND category='trade' ORDER BY 1",
                        (uid,),
                    )
                    if r[0]
                ]
                points = broker_points(conn, uid, data["now"] - days * 86400)
                data["curve"] = points
            data["settings"] = p.model_dump() if p else None
            if memory.enabled(p):
                data["long_term"] = memory.snapshot(conn, uid, p)
            data["turns"] = store.recent(conn, uid, 25) if p and p.memory else []
            data["online"] = store.enabled() and bool(data["capabilities"])
            return data

    @api.put("/settings")
    def save(
        payload: store.Preferences, x_telegram_init_data: str = Header(default="")
    ):
        uid = identify(x_telegram_init_data, "change", 12)
        try:
            with db() as conn:
                if payload.external and not (
                    store.cache(conn, "capabilities", 300) or {}
                ).get("openai"):
                    raise ValueError("provider")
                store.save(conn, uid, payload)
        except ValueError:
            raise HTTPException(
                409, "Check BingX connection or service availability"
            ) from None
        return {"ok": True}

    def submit(init, request_id, text="", *, trade_ref=None):
        uid = identify(init, "ask", 12)
        with db() as conn:
            capabilities = store.cache(conn, "capabilities", 300)
            if not capabilities or (
                trade_ref is not None and not capabilities.get("trade_review")
            ):
                raise HTTPException(503, "Worker offline")
            try:
                tid = store.enqueue(
                    conn, uid, text, "web" + str(request_id), "web", trade_ref=trade_ref
                )
            except LookupError:
                raise HTTPException(404, "Trade unavailable") from None
            except ValueError as err:
                raise HTTPException(
                    429 if str(err) == "quota" else 400, "Cannot submit"
                ) from None
        return {"id": tid}

    @api.post("/ask")
    def ask(payload: Ask, x_telegram_init_data: str = Header(default="")):
        return submit(x_telegram_init_data, payload.request_id, payload.text)

    @api.post("/trade-review")
    def trade_review(
        payload: TradeReview, x_telegram_init_data: str = Header(default="")
    ):
        return submit(
            x_telegram_init_data, payload.request_id, trade_ref=payload.trade_ref
        )

    @api.get("/answer/{turn_id}")
    def poll(turn_id: int, x_telegram_init_data: str = Header(default="")):
        uid = identify(x_telegram_init_data, "poll", 110)
        with db() as conn:
            row = conn.execute(
                "SELECT answer,model FROM advisor_turns WHERE id=%s AND uid=%s",
                (turn_id, uid),
            ).fetchone()
            if not row:
                raise HTTPException(404, "Question unavailable")
            return dict(answer=row[0], model=row[1])

    @api.delete("/memory/{item}")
    def forget_memory(item: int, x_telegram_init_data: str = Header(default="")):
        uid = identify(x_telegram_init_data, "change", 12)
        with db() as conn:
            p, _ = store.profile(conn, uid, True)
            if not memory.enabled(p) or not memory.erase(conn, uid, item):
                raise HTTPException(404, "Memory unavailable")
        return {"ok": True}

    @api.delete("/memory")
    def reset_memory(x_telegram_init_data: str = Header(default="")):
        uid = identify(x_telegram_init_data, "change", 12)
        with db() as conn:
            p, _ = store.profile(conn, uid, True)
            if not memory.enabled(p):
                raise HTTPException(404, "Memory unavailable")
            memory.erase(conn, uid)
        return {"ok": True}

    @api.delete("/conversation")
    def reset(x_telegram_init_data: str = Header(default="")):
        with db() as conn:
            store.clear(conn, identify(x_telegram_init_data, "change", 12))
        return {"ok": True}

    @api.delete("")
    def forget(x_telegram_init_data: str = Header(default="")):
        with db() as conn:
            store.forget(conn, identify(x_telegram_init_data, "change", 12))
        return {"ok": True}

    return api


def broker_points(conn, uid, after):
    # End-of-hour equity samples, including open PnL, deposits and withdrawals.
    return [
        dict(at=r[0], equity=r[1])
        for r in conn.execute(
            """
        SELECT DISTINCT ON (ts/3600) ts,fields->'equity' FROM advisor_records
        WHERE uid=%s AND category='equity' AND ts>=%s AND fields->>'equity' IS NOT NULL
        ORDER BY ts/3600,ts DESC""",
            (uid, after),
        )
    ]
