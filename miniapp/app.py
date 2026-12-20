from __future__ import annotations

import hashlib
import hmac
import html
import json
import logging
import math
import os
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qsl

import psycopg
import requests
from fastapi import APIRouter, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr
from fastapi.exceptions import RequestValidationError

try:
    from .sizing import position_size_for_contract
    from .schema import apply_migrations
    from .bingx_agent import verify_direct_referral
    from .referrals import (
        effective_subscription_price,
        referral_snapshot,
        review_referral_claim,
        submit_referral_claim,
    )
except ImportError:
    # Railway deploys miniapp/ as the service root, so app.py is a top-level module.
    from sizing import position_size_for_contract
    from schema import apply_migrations
    from bingx_agent import verify_direct_referral
    from referrals import (
        effective_subscription_price,
        referral_snapshot,
        review_referral_claim,
        submit_referral_claim,
    )

try:
    from . import bingx_account as accounts, bingx_demo, tracking, groups, signal_markets, signal_preferences
except ImportError:
    import bingx_account as accounts, bingx_demo, tracking, groups, signal_markets, signal_preferences

logger = logging.getLogger("ucb.miniapp")


BASE_DIR = Path(__file__).resolve().parent
DATABASE_URL = os.getenv("DATABASE_URL", "")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
DEMO_MODE = os.getenv("MINI_APP_DEMO_MODE", "false").lower() in {"1", "true", "yes"}
DEMO_USER_ID = int(os.getenv("DEMO_USER_ID", "10001"))
TELEGRAM_AUTH_MAX_AGE_SECONDS = int(os.getenv("TELEGRAM_AUTH_MAX_AGE_SECONDS", "3600"))
PAYMENT_AMOUNT = os.getenv("SUBSCRIPTION_PRICE_USDT", "29.99")
PAYMENT_DAYS = int(os.getenv("SUBSCRIPTION_DAYS", "30"))
PAYMENT_NETWORK = os.getenv("USDT_PAYMENT_NETWORK", "TRC20 (Tron)")
PAYMENT_WALLET = os.getenv("USDT_PAYMENT_ADDRESS", "")
REFERRAL_PRICE = os.getenv("REFERRAL_SUBSCRIPTION_PRICE_USDT", "10.00")
REFERRAL_CODE = os.getenv("BINGX_REFERRAL_CODE", "D8PYH62T").strip().upper()
REFERRAL_URL = os.getenv(
    "BINGX_REFERRAL_URL", f"https://bingx.com/invite/{REFERRAL_CODE}/"
).strip()
ADMIN_CHAT_IDS = tuple(
    item.strip()
    for item in os.getenv("ADMIN_CHAT_IDS", os.getenv("TELEGRAM_CHAT_ID", "")).split(",")
    if item.strip()
)
FREE_TRIAL_SIGNALS = int(os.getenv("FREE_TRIAL_SIGNALS", "5"))
SCANNER_HEALTH_MAX_AGE_SECONDS = int(os.getenv("SCANNER_HEALTH_MAX_AGE_SECONDS", "5400"))
SUPPORTED_LANGUAGES = {"en", "ru", "de", "fr", "es"}
APP_STARTED_AT = time.monotonic()
BINGX_ICON_CDN = "https://static-app.bb-os.com/icon"
BINGX_ICON_ALIASES = {
    "10000NEX": "NEX",
    "10000SATS": "SATS",
    "1000BONK": "BONK",
    "1000SHIB": "SHIB",
    "AERO": "aero",
    "PLAYSOUT": "PlaysOut",
}
MAX_ASSET_ICON_BYTES = 512 * 1024


def normalize_usdt_symbol(symbol: str) -> Optional[str]:
    market = str(symbol or "").upper().strip().split(":", 1)[0]
    normalized = market.replace("/", "_").replace("-", "_")
    return normalized if normalized.endswith("_USDT") else None

PAYMENT_MESSAGES = {
    "en": (
        "🔒 <b>Monthly access</b>\n\nAccess for <b>{days} days</b>: <b>{amount} USDT</b>.\n"
        "Send exactly {amount} USDT.\n"
        "Network: <b>{network}</b>\nWallet:\n<code>{wallet}</code>\n\n"
        "After payment, send:\n<code>/paid TX_HASH</code>\n\n"
        "The bot will verify the transaction and activate access automatically."
    ),
    "ru": (
        "🔒 <b>Месячный доступ</b>\n\nДоступ на <b>{days} дней</b>: <b>{amount} USDT</b>.\n"
        "Переведи ровно {amount} USDT.\n"
        "Сеть: <b>{network}</b>\nКошелёк:\n<code>{wallet}</code>\n\n"
        "После перевода отправь:\n<code>/paid TX_HASH</code>\n\n"
        "Бот проверит транзакцию и автоматически активирует доступ."
    ),
    "de": (
        "🔒 <b>Monatlicher Zugang</b>\n\nZugang für <b>{days} Tage</b>: <b>{amount} USDT</b>.\n"
        "Sende genau {amount} USDT.\n"
        "Netzwerk: <b>{network}</b>\nWallet:\n<code>{wallet}</code>\n\n"
        "Sende nach der Zahlung:\n<code>/paid TX_HASH</code>\n\n"
        "Der Bot prüft die Transaktion und aktiviert den Zugang automatisch."
    ),
    "fr": (
        "🔒 <b>Accès mensuel</b>\n\nAccès pendant <b>{days} jours</b> : <b>{amount} USDT</b>.\n"
        "Envoie exactement {amount} USDT.\n"
        "Réseau : <b>{network}</b>\nPortefeuille :\n<code>{wallet}</code>\n\n"
        "Après le paiement, envoie :\n<code>/paid TX_HASH</code>\n\n"
        "Le bot vérifiera la transaction et activera automatiquement l'accès."
    ),
    "es": (
        "🔒 <b>Acceso mensual</b>\n\nAcceso durante <b>{days} días</b>: <b>{amount} USDT</b>.\n"
        "Envía exactamente {amount} USDT.\n"
        "Red: <b>{network}</b>\nBilletera:\n<code>{wallet}</code>\n\n"
        "Después del pago, envía:\n<code>/paid TX_HASH</code>\n\n"
        "El bot verificará la transacción y activará el acceso automáticamente."
    ),
}

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="UCB Trading Mini App", docs_url=None, redoc_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
profile_api = APIRouter()
billing_api = APIRouter()
signals_api = APIRouter()
personal_api = APIRouter()


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._events = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, scope: str, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        bucket_key = (scope, key)
        with self._lock:
            bucket = self._events[bucket_key]
            while bucket and bucket[0] <= now - window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                raise HTTPException(429, "Too many requests")
            bucket.append(now)
            if len(self._events) > 10_000:
                self._events = defaultdict(deque, {item: events for item, events in self._events.items() if events})


rate_limiter = SlidingWindowLimiter()
market_cache = {}
market_cache_lock = threading.Lock()
demo_signal_preferences = {}
demo_signal_preferences_lock = threading.Lock()


class HttpMetrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests = defaultdict(int)
        self._duration_seconds = defaultdict(float)

    @staticmethod
    def normalize_path(path: str) -> str:
        if path.startswith("/api/market/"):
            return "/api/market/:symbol"
        if path.startswith("/api/asset-icon/"):
            return "/api/asset-icon/:symbol"
        known = {
            "/", "/health", "/metrics", "/api/me", "/api/settings", "/api/signals",
            "/api/payment-instructions", "/api/payment", "/api/bingx-referral",
            "/api/bingx-demo-account",
        }
        return path if path in known else "/other"

    def record(self, path: str, status_code: int, duration_seconds: float) -> None:
        key = (self.normalize_path(path), int(status_code))
        with self._lock:
            self._requests[key] += 1
            self._duration_seconds[key] += max(0.0, duration_seconds)

    def prometheus(self) -> str:
        with self._lock:
            requests_snapshot = dict(self._requests)
            durations_snapshot = dict(self._duration_seconds)
        lines = [
            "# HELP ucb_app_uptime_seconds Mini App process uptime.",
            "# TYPE ucb_app_uptime_seconds gauge",
            f"ucb_app_uptime_seconds {time.monotonic() - APP_STARTED_AT:.3f}",
            "# HELP ucb_http_requests_total HTTP responses by normalized path and status.",
            "# TYPE ucb_http_requests_total counter",
        ]
        for (path, status), count in sorted(requests_snapshot.items()):
            labels = f'path="{path}",status="{status}"'
            lines.append(f"ucb_http_requests_total{{{labels}}} {count}")
            lines.append(f"ucb_http_request_duration_seconds_sum{{{labels}}} {durations_snapshot[(path, status)]:.6f}")
        return "\n".join(lines) + "\n"


http_metrics = HttpMetrics()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    started_at = time.monotonic()
    try:
        response = await call_next(request)
    except Exception:
        http_metrics.record(request.url.path, 500, time.monotonic() - started_at)
        raise
    http_metrics.record(request.url.path, response.status_code, time.monotonic() - started_at)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'self'; "
        "script-src 'self' https://unpkg.com; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    if request.url.path.startswith("/api/asset-icon/"):
        response.headers["Cache-Control"] = "public, max-age=86400, stale-if-error=604800"
    elif request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


class SettingsUpdate(BaseModel):
    language: Optional[str] = None
    deposit: Optional[float] = Field(default=None, gt=0, le=1_000_000_000)
    risk_pct: Optional[float] = Field(default=None, ge=0.1, le=5)
    leverage: Optional[float] = Field(default=None, ge=1, le=100)
    margin: Optional[str] = None
    signal_groups: Optional[list[str]] = None
    signal_preferences: Optional[dict[str, list[str]]] = None


class PaymentClaim(BaseModel):
    tx_hash: str = Field(pattern=r"^[0-9a-fA-F]{64}$")


class BingxReferralClaim(BaseModel):
    bingx_uid: str = Field(pattern=r"^[0-9]{6,20}$")


@contextmanager
def db():
    if not DATABASE_URL:
        yield None
        return
    with psycopg.connect(DATABASE_URL) as connection:
        yield connection


def init_db() -> None:
    if not DATABASE_URL:
        logger.warning("DATABASE_URL missing; signed Telegram sessions will be unavailable")
        return
    apply_migrations(DATABASE_URL)


def normalize_language(value: Optional[str]) -> str:
    language = (value or "en").split("-")[0].lower()
    return language if language in SUPPORTED_LANGUAGES else "en"


def telegram_user(init_data: str) -> dict:
    if not init_data:
        if DEMO_MODE and not DATABASE_URL:
            return {"id": DEMO_USER_ID, "first_name": "Nikita", "language_code": "en"}
        raise HTTPException(401, "Open this app from Telegram")
    if not BOT_TOKEN:
        raise HTTPException(503, "Telegram authentication is not configured")
    if len(init_data) > 8192:
        raise HTTPException(400, "Telegram session data is too large")

    values = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = values.pop("hash", "")
    try:
        auth_date = int(values.get("auth_date", "0") or 0)
    except (TypeError, ValueError) as exc:
        raise HTTPException(401, "Telegram session expired") from exc
    age = time.time() - auth_date
    if not received_hash or age < -30 or age > TELEGRAM_AUTH_MAX_AGE_SECONDS:
        raise HTTPException(401, "Telegram session expired")

    data_check_string = "\n".join(f"{key}={values[key]}" for key in sorted(values))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise HTTPException(401, "Invalid Telegram signature")

    try:
        user = json.loads(values["user"])
        int(user["id"])
        return user
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(401, "Telegram user missing") from exc


def get_user(x_telegram_init_data: str = Header(default="")) -> dict:
    return telegram_user(x_telegram_init_data)


def require_database(init_data: str) -> None:
    """A real Telegram session with no database must not fall back to demo data."""
    if init_data and not DATABASE_URL:
        raise HTTPException(503, "Database is not configured")


def _open_invoice_amount(user_id: int) -> str:
    try:
        from .billing import ensure_open_invoice
    except ImportError:
        from billing import ensure_open_invoice

    with db() as connection:
        base_amount = effective_subscription_price(
            connection,
            user_id,
            PAYMENT_AMOUNT,
            REFERRAL_PRICE,
        )
        invoice = ensure_open_invoice(connection, user_id, base_amount)
    if not invoice:
        raise HTTPException(503, "Payment invoice could not be created")
    return str(invoice["expected_amount"])


def scanner_status() -> dict:
    """Live flag and last successful scan time for the signed-in panel.

    Public /health stays a process and database check.
    """
    quiet = {"scanner_live": False, "last_scan_at": None}
    if not DATABASE_URL:
        return quiet
    try:
        with db() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT EXTRACT(EPOCH FROM MAX(last_success_at))
                FROM runtime_health
                WHERE component = 'plan_scanner'
                """
            )
            row = cursor.fetchone()
        if not row or row[0] is None:
            return quiet
        scanned_at = float(row[0])
        return {
            "scanner_live": time.time() - scanned_at <= SCANNER_HEALTH_MAX_AGE_SECONDS,
            "last_scan_at": datetime.fromtimestamp(scanned_at, timezone.utc).isoformat(),
        }
    except Exception:
        logger.warning("scanner heartbeat read failed")
        return quiet


def scanner_is_live() -> bool:
    return bool(scanner_status()["scanner_live"])


def _verify_tx(tx_hash: str, expected_amount: str) -> dict:
    import sys

    root = str(BASE_DIR.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from core.tron_payment import TronPaymentVerifier

    verifier = TronPaymentVerifier(
        PAYMENT_WALLET,
        PAYMENT_AMOUNT,
        api_key=os.getenv("TRONGRID_API_KEY", ""),
    )
    return verifier.verify(tx_hash, expected_amount=expected_amount)


def _settle_tx(user_id: int, tx_hash: str, verification: dict, expected_amount: str) -> dict:
    try:
        from .billing import PaymentRejected, settle_payment_transaction
    except ImportError:
        from billing import PaymentRejected, settle_payment_transaction

    details = {key: value for key, value in verification.items() if key not in {"ok", "tx_hash"}}
    duration = PAYMENT_DAYS * 24 * 60 * 60
    with db() as connection:
        result = settle_payment_transaction(
            connection,
            user_id=user_id,
            tx_hash=tx_hash,
            paid_amount=verification.get("paid_amount"),
            expected_amount=expected_amount,
            duration_seconds=duration,
            details=details,
        )
        if not result.get("ok"):
            raise PaymentRejected(result)
        return result


def subscription_fields(user_id: int | None = None, *, exact: bool = False) -> dict:
    base_amount = str(PAYMENT_AMOUNT)
    referral = {
        "bingx_uid": None,
        "status": "none",
    }
    if DATABASE_URL and user_id is not None:
        with db() as connection:
            referral = referral_snapshot(connection, user_id)
            base_amount = str(
                effective_subscription_price(
                    connection,
                    user_id,
                    PAYMENT_AMOUNT,
                    REFERRAL_PRICE,
                )
            )
    amount = _open_invoice_amount(user_id) if exact and DATABASE_URL and user_id is not None else base_amount
    return {
        "subscription_price_usdt": base_amount,
        "subscription_days": PAYMENT_DAYS,
        "payment_amount_usdt": amount,
        "bingx_referral_price_usdt": str(REFERRAL_PRICE),
        "bingx_referral_code": REFERRAL_CODE,
        "bingx_referral_url": REFERRAL_URL,
        "bingx_referral_uid": referral.get("bingx_uid"),
        "bingx_referral_status": referral.get("status", "none"),
        "bingx_referral_verified": referral.get("status") == "verified",
    }


PAID_SIGNALS_SQL = f"""
WITH mine AS (
    SELECT s.*
    FROM signals s
    JOIN user_signal_access a ON a.signal_id = s.id
    WHERE a.telegram_user_id = %s
      AND s.source NOT IN ('scanner', 'spike', 'smc', 'scalp')
)
SELECT id, symbol, side, confidence, price, entry, stop, tp1, tp2,
       price_unit, contract_size, vol_unit, min_vol, max_vol, max_leverage, min_notional,
       created_at, source, reason, regime, timeframe, strategy_metadata
FROM (
    SELECT id, symbol, side, confidence, price, entry, stop, tp1, tp2,
           price_unit, contract_size, vol_unit, min_vol, max_vol, max_leverage, min_notional,
           created_at, source, reason, regime, timeframe, strategy_metadata
    FROM signals shared
    WHERE source = 'scanner'
      AND UPPER(symbol) ~ '(_USDT|/USDT)(:USDT)?$'
      AND NOT EXISTS (
          SELECT 1 FROM mine p
          WHERE p.source = 'personal_scanner' AND p.symbol = shared.symbol AND p.side = shared.side
            AND p.strategy_metadata->>'version' = shared.strategy_metadata->>'version'
            AND p.strategy_metadata->>'decision_key' = shared.strategy_metadata->>'decision_key'
      )
    UNION
    SELECT s.id, s.symbol, s.side, s.confidence, s.price, s.entry,
           s.stop, s.tp1, s.tp2, s.price_unit, s.contract_size, s.vol_unit,
           s.min_vol, s.max_vol, s.max_leverage, s.min_notional, s.created_at, s.source,
           s.reason, s.regime, s.timeframe, s.strategy_metadata
    FROM mine s
    WHERE UPPER(s.symbol) ~ '(_USDT|/USDT)(:USDT)?$'
) history
WHERE symbol = ANY(%s) OR id = ANY(%s)
ORDER BY created_at DESC
LIMIT 30
"""

TRIAL_SIGNALS_SQL = f"""
SELECT s.id, s.symbol, s.side, s.confidence, s.price, s.entry,
       s.stop, s.tp1, s.tp2, s.price_unit, s.contract_size, s.vol_unit,
       s.min_vol, s.max_vol, s.max_leverage, s.min_notional, s.created_at, s.source,
       s.reason, s.regime, s.timeframe, s.strategy_metadata
FROM signals s
JOIN user_signal_access a ON a.signal_id = s.id
WHERE a.telegram_user_id = %s
  AND s.source NOT IN ('spike','smc','scalp')
  AND (s.symbol = ANY(%s) OR s.id = ANY(%s))
  AND UPPER(s.symbol) ~ '(_USDT|/USDT)(:USDT)?$'
ORDER BY s.created_at DESC
LIMIT %s
"""

REQUESTED_SIGNAL_SQL = f"""
SELECT s.id, s.symbol, s.side, s.confidence, s.price, s.entry,
       s.stop, s.tp1, s.tp2, s.price_unit, s.contract_size, s.vol_unit,
       s.min_vol, s.max_vol, s.max_leverage, s.min_notional, s.created_at, s.source,
       s.reason, s.regime, s.timeframe, s.strategy_metadata
FROM signals s
JOIN user_signal_access a ON a.signal_id = s.id
WHERE a.telegram_user_id = %s
  AND s.id = %s
  AND s.source NOT IN ('spike','smc','scalp')
  AND UPPER(s.symbol) ~ '(_USDT|/USDT)(:USDT)?$'
LIMIT 1
"""


def demo_profile(user: dict) -> dict:
    pilot = signal_preferences.enabled()
    with demo_signal_preferences_lock:
        selection = demo_signal_preferences.get(int(user["id"])) if pilot else None
    return {
        "telegram_user_id": int(user["id"]),
        "first_name": user.get("first_name", "Trader"),
        "language": normalize_language(user.get("language_code")),
        "deposit": 400.0,
        "signal_groups": None,
        "signal_direction_pilot": pilot,
        "signal_preferences": selection,
        "signal_markets": list(signal_markets.SIGNAL_SYMBOLS),
        "bingx_account": {"connected": False},
        "risk_pct": 1.0,
        "leverage": 10.0,
        "margin": "cross",
        "trial_left": 3,
        "trial_total": FREE_TRIAL_SIGNALS,
        "has_paid_access": False,
        "paid_until": None,
        "payment_status": None,
        "payment_wallet": PAYMENT_WALLET,
        "payment_network": PAYMENT_NETWORK,
        "scanner_live": False,
        "last_scan_at": None,
        "bot_username": bot_username(),
        **subscription_fields(),
    }


def _target_profit_usdt(
    *, side: str, entry, target, qty, position_fraction: float
) -> float | None:
    try:
        entry_value = float(entry)
        target_value = float(target)
        qty_value = float(qty)
        fraction_value = float(position_fraction)
    except (TypeError, ValueError):
        return None
    if not all(
        math.isfinite(value)
        for value in (entry_value, target_value, qty_value, fraction_value)
    ):
        return None
    if qty_value <= 0 or fraction_value <= 0:
        return None
    direction = str(side or "").upper()
    if direction == "LONG":
        move = target_value - entry_value
    elif direction == "SHORT":
        move = entry_value - target_value
    else:
        return None
    if move <= 0:
        return None
    return qty_value * move * fraction_value


def attach_personal_sizing(signal: dict, profile: dict) -> dict:
    if profile.get("balance_unavailable"):
        return {**signal, "sizing": None, "sizing_error": "bingx_balance_unavailable"}
    if signal.get("source") in {"spike", "smc", "listing"}:
        # These are informational alerts, not complete executable trade plans.
        return {**signal, "sizing": None}
    sizing = position_size_for_contract(
        signal,
        signal.get("entry"),
        signal.get("stop"),
        profile.get("deposit") or 0,
        profile.get("risk_pct") or 0,
        profile.get("leverage") or 1,
    )
    tp1_profit = _target_profit_usdt(
        side=signal.get("side"),
        entry=signal.get("entry"),
        target=signal.get("tp1"),
        qty=sizing.get("qty"),
        position_fraction=0.5,
    )
    tp2_profit = _target_profit_usdt(
        side=signal.get("side"),
        entry=signal.get("entry"),
        target=signal.get("tp2"),
        qty=sizing.get("qty"),
        position_fraction=0.5,
    )
    total_profit = (
        tp1_profit + tp2_profit
        if tp1_profit is not None and tp2_profit is not None
        else None
    )
    return {
        **signal,
        "sizing": {
            key: sizing[key]
            for key in (
                "risk_budget_usdt", "risk_usdt", "position_usdt", "margin_usdt",
                "qty", "contract_vol", "effective_leverage", "requested_leverage",
                "max_leverage", "min_notional",
            )
        }
        | {
            "tp1_profit_usdt": tp1_profit,
            "tp2_profit_usdt": tp2_profit,
            "total_profit_usdt": total_profit,
            "tradable": not sizing["errors"],
            "errors": sizing["errors"],
        },
    }


@lru_cache(maxsize=1)
def bot_username() -> str:
    if not BOT_TOKEN:
        return ""
    try:
        response = requests.get(
            f"https://api.telegram.org/bot{BOT_TOKEN}/getMe",
            timeout=8,
        )
        response.raise_for_status()
        result = response.json().get("result") or {}
        return str(result.get("username") or "")
    except (requests.RequestException, ValueError, TypeError):
        return ""


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


def _asset_icon_name(symbol: str) -> str:
    key = str(symbol or "").strip().upper()
    if not key or len(key) > 40 or not key.isalnum():
        raise HTTPException(422, "Invalid asset symbol")
    return BINGX_ICON_ALIASES.get(key, key)


@lru_cache(maxsize=1024)
def _download_bingx_icon(symbol: str) -> bytes:
    icon_name = _asset_icon_name(symbol)
    response = requests.get(
        f"{BINGX_ICON_CDN}/{icon_name}.png",
        timeout=8,
        headers={"User-Agent": "ucb-miniapp/1.0", "Accept": "image/png"},
    )
    response.raise_for_status()
    content = bytes(response.content)
    content_type = str(response.headers.get("Content-Type") or "").lower()
    if (
        not content_type.startswith("image/png")
        or not content.startswith(b"\x89PNG\r\n\x1a\n")
        or len(content) > MAX_ASSET_ICON_BYTES
    ):
        raise ValueError("Unexpected BingX icon response")
    return content


@app.get("/api/asset-icon/{symbol}")
def asset_icon(symbol: str, request: Request):
    client = request.client.host if request.client else "unknown"
    rate_limiter.check("asset_icon", client, limit=120, window_seconds=60)
    icon_name = _asset_icon_name(symbol)
    try:
        content = _download_bingx_icon(icon_name)
    except requests.HTTPError as exc:
        status = getattr(exc.response, "status_code", 502)
        raise HTTPException(404 if status == 404 else 502, "Asset icon unavailable") from exc
    except (requests.RequestException, ValueError, TypeError) as exc:
        raise HTTPException(502, "Asset icon unavailable") from exc
    return Response(
        content=content,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400, stale-if-error=604800"},
    )


@app.get("/health")
def health():
    if not DATABASE_URL:
        return {"ok": True}
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3) as connection:
            connection.execute("SELECT 1")
        return {"ok": True}
    except Exception:
        return JSONResponse(status_code=503, content={"ok": False})


def _metrics_token_matches(authorization: str, metrics_token: str) -> bool:
    expected = os.getenv("METRICS_TOKEN", "")
    if not expected:
        return False
    presented = metrics_token or ""
    if authorization.lower().startswith("bearer "):
        presented = authorization[7:].strip()
    if not presented:
        return False
    return hmac.compare_digest(presented, expected)


@app.get("/metrics", response_class=PlainTextResponse)
def metrics(
    authorization: str = Header(default=""),
    x_metrics_token: str = Header(default=""),
):
    if not _metrics_token_matches(authorization, x_metrics_token):
        raise HTTPException(401, "Metrics token required")
    return http_metrics.prometheus()


@profile_api.get("/api/me")
def me(x_telegram_init_data: str = Header(default="")):
    user = get_user(x_telegram_init_data)
    rate_limiter.check("profile", str(user["id"]), limit=60, window_seconds=60)
    require_database(x_telegram_init_data)
    if not DATABASE_URL:
        return demo_profile(user)

    user_id = int(user["id"])
    fallback_language = normalize_language(user.get("language_code"))
    with db() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO user_profiles (telegram_user_id, language)
            VALUES (%s, %s)
            ON CONFLICT (telegram_user_id) DO NOTHING
            """,
            (user_id, fallback_language),
        )
        cursor.execute(
            "INSERT INTO subscriptions (telegram_user_id) VALUES (%s) ON CONFLICT DO NOTHING",
            (user_id,),
        )
        cursor.execute(
            """
            SELECT p.language, p.deposit, p.risk_pct, p.leverage, p.margin,
                   s.trial_used, s.paid_until, s.payment_status,
                   EXISTS (SELECT 1 FROM telegram_delivery_pauses d
                           WHERE d.telegram_user_id = p.telegram_user_id)
            FROM user_profiles p
            JOIN subscriptions s USING (telegram_user_id)
            WHERE p.telegram_user_id = %s
            """,
            (user_id,),
        )
        row = cursor.fetchone()
        connection.commit()

    with db() as connection:
        account = accounts.account_status(connection, user_id)
        balance_unavailable = False
        balance = None
        if account['connected']:
            try:
                balance = accounts.refresh_balance(connection, user_id)
                account = accounts.account_status(connection, user_id)
            except accounts.AccountUnavailable:
                balance_unavailable = True
        selected_groups = groups.load_groups(connection, user_id)
        pilot = signal_preferences.enabled()
        selection = signal_preferences.load(connection, user_id) if pilot else None
    return {
        "telegram_user_id": user_id,
        "signal_groups": selected_groups,
        "signal_direction_pilot": pilot,
        "signal_preferences": selection,
        "signal_markets": list(signal_markets.SIGNAL_SYMBOLS),
        "bingx_account": {**account, "unavailable": balance_unavailable},
        "first_name": user.get("first_name", "Trader"),
        "language": row[0],
        "deposit": (None if balance_unavailable else balance) if account["connected"] else (float(row[1]) if row[1] is not None else None),
        "risk_pct": float(row[2]),
        "leverage": float(row[3]),
        "margin": row[4],
        "trial_left": max(0, FREE_TRIAL_SIGNALS - int(row[5])),
        "trial_total": FREE_TRIAL_SIGNALS,
        "has_paid_access": bool(row[6] and row[6] > datetime.now(timezone.utc)),
        "paid_until": row[6].isoformat() if row[6] else None,
        "payment_status": row[7],
        "telegram_delivery_paused": row[8],
        "payment_wallet": PAYMENT_WALLET,
        "payment_network": PAYMENT_NETWORK,
        **scanner_status(),
        "bot_username": bot_username(),
        **subscription_fields(user_id, exact=True),
    }


@profile_api.patch("/api/settings")
def update_settings(payload: SettingsUpdate, x_telegram_init_data: str = Header(default="")):
    user = get_user(x_telegram_init_data)
    require_database(x_telegram_init_data)
    if payload.language is not None and payload.language not in SUPPORTED_LANGUAGES:
        raise HTTPException(422, "Unsupported language")
    if payload.margin is not None and payload.margin not in {"cross", "isolated"}:
        raise HTTPException(422, "Unsupported margin mode")
    if 'signal_groups' in payload.model_fields_set:
        try:
            groups.validate_groups(payload.signal_groups)
        except ValueError:
            raise HTTPException(422, 'Invalid coin groups') from None
    set_direction_preferences = 'signal_preferences' in payload.model_fields_set
    selection = None
    if set_direction_preferences:
        if not signal_preferences.enabled():
            raise HTTPException(404, "Direction pilot is not enabled")
        try:
            selection = signal_preferences.validate(payload.signal_preferences)
        except ValueError:
            raise HTTPException(422, "Invalid signal preferences") from None
    result = {"ok": True, "signal_preferences": selection} if set_direction_preferences else {"ok": True}
    if not DATABASE_URL:
        if set_direction_preferences:
            with demo_signal_preferences_lock:
                if selection is None:
                    demo_signal_preferences.pop(int(user["id"]), None)
                else:
                    demo_signal_preferences[int(user["id"])] = selection
        return result

    updates = payload.model_dump(exclude_none=True, exclude={'signal_preferences'})
    if 'signal_groups' in payload.model_fields_set:
        try:
            updates['signal_groups'] = groups.validate_groups(payload.signal_groups)
        except ValueError:
            raise HTTPException(422, 'Invalid coin groups') from None
        from psycopg.types.json import Jsonb
        updates['signal_groups'] = Jsonb(updates['signal_groups']) if updates['signal_groups'] is not None else None
    if set_direction_preferences:
        from psycopg.types.json import Jsonb
        updates['signal_preferences'] = Jsonb(selection) if selection is not None else None
    if not updates:
        return {"ok": True}
    columns = {key: key for key in ("language", "deposit", "risk_pct", "leverage", "margin",
                                    "signal_groups", "signal_preferences")}
    if 'deposit' in updates:
        with db() as connection:
            if accounts.account_status(connection, int(user['id']))['connected']:
                raise HTTPException(409, 'Balance is managed by BingX')
    assignments = ", ".join(f"{columns[key]} = %s" for key in updates)
    values = list(updates.values())
    with db() as connection, connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO user_profiles (telegram_user_id) VALUES (%s) ON CONFLICT DO NOTHING",
            (int(user["id"]),),
        )
        cursor.execute(
            f"UPDATE user_profiles SET {assignments}, updated_at = NOW() WHERE telegram_user_id = %s",
            (*values, int(user["id"])),
        )
        connection.commit()
    return result


def _notify_referral_admins(user: dict, bingx_uid: str) -> None:
    if not BOT_TOKEN or not ADMIN_CHAT_IDS:
        return
    user_id = int(user["id"])
    name = html.escape(str(user.get("first_name") or "Trader"))
    text = (
        "🤝 <b>Новая заявка BingX-реферала</b>\n\n"
        f"Telegram: <b>{name}</b> · <code>{user_id}</code>\n"
        f"BingX UID: <code>{html.escape(bingx_uid)}</code>\n"
        f"Код: <code>{html.escape(REFERRAL_CODE)}</code>\n\n"
        "Автоматическая проверка BingX временно недоступна. "
        "Проверь UID в Partner Hub → Users, затем отправь:\n"
        f"<code>/approve_referral {user_id}</code>\n"
        "или\n"
        f"<code>/reject_referral {user_id}</code>"
    )
    for admin_id in ADMIN_CHAT_IDS:
        try:
            response = requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": admin_id, "text": text, "parse_mode": "HTML"},
                timeout=8,
            )
            response.raise_for_status()
        except requests.RequestException:
            logger.warning("referral admin notification failed admin_id=%s", admin_id)


def _automatic_referral_review(user_id: int, bingx_uid: str) -> dict:
    verification = verify_direct_referral(bingx_uid)
    target_status = {
        "verified": "verified",
        "not_eligible": "rejected",
    }.get(verification["status"])
    if not target_status:
        logger.warning(
            "automatic referral review deferred user_id=%s reason=%s",
            user_id,
            verification["reason"],
        )
        return {"status": "pending", "verification_reason": verification["reason"]}
    try:
        with db() as connection:
            reviewed = review_referral_claim(
                connection,
                user_id=user_id,
                status=target_status,
                reviewed_by=0,
                expected_bingx_uid=bingx_uid,
            )
    except Exception:
        logger.exception("automatic referral review save failed user_id=%s", user_id)
        return {"status": "pending", "verification_reason": "save_failed"}
    if not reviewed:
        return {"status": "pending", "verification_reason": "claim_changed"}
    return {
        "status": reviewed["status"],
        "verification_reason": verification["reason"],
    }


@billing_api.post("/api/bingx-referral")
def claim_bingx_referral(
    payload: BingxReferralClaim,
    x_telegram_init_data: str = Header(default=""),
):
    user = get_user(x_telegram_init_data)
    require_database(x_telegram_init_data)
    if not DATABASE_URL:
        raise HTTPException(503, "Database is not configured")
    user_id = int(user["id"])
    rate_limiter.check("bingx-referral", str(user_id), limit=5, window_seconds=3600)
    try:
        with db() as connection:
            result = submit_referral_claim(
                connection,
                user_id=user_id,
                bingx_uid=payload.bingx_uid,
                referral_code=REFERRAL_CODE,
            )
    except psycopg.errors.UniqueViolation:
        result = {"ok": False, "reason": "uid_used"}
    if not result.get("ok"):
        return JSONResponse(status_code=409, content=result)
    if result.get("status") == "pending":
        result.update(_automatic_referral_review(user_id, result["bingx_uid"]))
    if result.get("status") == "pending":
        _notify_referral_admins(user, result["bingx_uid"])
    return {
        **result,
        "referral_price_usdt": str(REFERRAL_PRICE),
        "referral_code": REFERRAL_CODE,
    }


@billing_api.post("/api/payment-instructions")
def payment_instructions(x_telegram_init_data: str = Header(default="")):
    user = get_user(x_telegram_init_data)
    require_database(x_telegram_init_data)
    rate_limiter.check("payment-instructions", str(user["id"]), limit=3, window_seconds=60)
    language = normalize_language(user.get("language_code"))
    if DATABASE_URL:
        with db() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT language FROM user_profiles WHERE telegram_user_id = %s",
                (int(user["id"]),),
            )
            row = cursor.fetchone()
            if row:
                language = normalize_language(row[0])
    if not BOT_TOKEN or not PAYMENT_WALLET:
        raise HTTPException(503, "Payment is not configured")
    amount = (
        _open_invoice_amount(int(user["id"]))
        if DATABASE_URL
        else str(PAYMENT_AMOUNT)
    )
    text = PAYMENT_MESSAGES[language].format(
        days=PAYMENT_DAYS,
        amount=html.escape(amount),
        network=html.escape(PAYMENT_NETWORK),
        wallet=html.escape(PAYMENT_WALLET),
    )
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": int(user["id"]), "text": text, "parse_mode": "HTML"},
            timeout=10,
        )
        response.raise_for_status()
        if not response.json().get("ok"):
            raise HTTPException(502, "Telegram rejected the message")
    except requests.RequestException as exc:
        raise HTTPException(502, "Could not send payment instructions") from exc
    return {"ok": True}


@billing_api.post("/api/payment")
def claim_payment(payload: PaymentClaim, x_telegram_init_data: str = Header(default="")):
    """Verify a transaction hash. A request without a confirmed hash does not grant access."""
    user = get_user(x_telegram_init_data)
    require_database(x_telegram_init_data)
    if not DATABASE_URL or not PAYMENT_WALLET:
        raise HTTPException(503, "Payment is not configured")
    rate_limiter.check("payment", str(user["id"]), limit=5, window_seconds=60)
    amount = _open_invoice_amount(int(user["id"]))
    try:
        verification = _verify_tx(payload.tx_hash, amount)
    except Exception:
        logger.warning("payment verification failed")
        return JSONResponse(
            status_code=422,
            content={"ok": False, "access_open": False, "reason": "not_found"},
        )
    if not verification.get("ok"):
        return JSONResponse(
            status_code=422,
            content={"ok": False, "access_open": False, "reason": verification.get("reason")},
        )
    try:
        settled = _settle_tx(
            user_id=int(user["id"]),
            tx_hash=payload.tx_hash,
            verification=verification,
            expected_amount=amount,
        )
    except Exception as exc:
        result = getattr(exc, "result", None)
        reason = result.get("reason") if isinstance(result, dict) else "save_failed"
        if not isinstance(result, dict):
            logger.warning("payment settle failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=422,
            content={"ok": False, "access_open": False, "reason": reason},
        )
    if not settled.get("ok"):
        return JSONResponse(
            status_code=422,
            content={"ok": False, "access_open": False, "reason": settled.get("reason")},
        )
    return {"ok": True, "access_open": True, "paid_until": settled.get("paid_until")}


@signals_api.get("/api/signals")
def signals(
    signal_id: Optional[int] = None,
    x_telegram_init_data: str = Header(default=""),
):
    user = get_user(x_telegram_init_data)
    rate_limiter.check("signals", str(user["id"]), limit=60, window_seconds=60)
    require_database(x_telegram_init_data)
    if not DATABASE_URL:
        profile = demo_profile(user)
        return [attach_personal_sizing(signal, profile) for signal in [
            {"id": 3, "symbol": "BTC_USDT", "side": "LONG", "confidence": 0.78, "price": 64120, "entry": 64000, "stop": 62800, "tp1": 65500, "tp2": 67000, "created_at": "2026-06-22T08:25:00Z", "source": "scanner", "reason": "trend_1d=up · trend_4h=up · regime=trend", "regime": "1d=up;4h=up;regime=trend", "timeframe": "4h", "trade_status": "tp1_reached", "entry_hit_at": "2026-06-22T08:40:00Z", "tp1_hit_at": "2026-06-22T12:10:00Z", "tp2_hit_at": None, "stop_hit_at": None, "expired_at": None, "last_price": 65710},
            {"id": 2, "symbol": "SOL_USDT", "side": "SHORT", "confidence": 0.69, "price": 147.9, "entry": 148.2, "stop": 152.6, "tp1": 141.5, "tp2": 136.8, "created_at": "2026-06-22T07:05:00Z", "source": "scanner", "reason": "trend_1d=down · trend_4h=down · regime=trend", "regime": "1d=down;4h=down;regime=trend", "timeframe": "4h", "trade_status": "active", "entry_hit_at": "2026-06-22T07:25:00Z", "tp1_hit_at": None, "tp2_hit_at": None, "stop_hit_at": None, "expired_at": None, "last_price": 145.4},
            {"id": 1, "symbol": "ETH_USDT", "side": "LONG", "confidence": 0.66, "price": 3551, "entry": 3540, "stop": 3448, "tp1": 3695, "tp2": 3820, "created_at": "2026-06-22T05:05:00Z", "source": "scanner", "reason": "trend_1d=up · trend_4h=flat · regime=range", "regime": "1d=up;4h=flat;regime=range", "timeframe": "4h", "trade_status": "waiting_entry", "entry_hit_at": None, "tp1_hit_at": None, "tp2_hit_at": None, "stop_hit_at": None, "expired_at": None, "last_price": 3551},
        ]]
    user_id = int(user["id"])
    with db() as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT paid_until FROM subscriptions WHERE telegram_user_id = %s",
            (user_id,),
        )
        access = cursor.fetchone()
        cursor.execute(
            "SELECT deposit, risk_pct, leverage FROM user_profiles WHERE telegram_user_id = %s",
            (user_id,),
        )
        profile_row = cursor.fetchone() or (None, 1, 10)
        profile = {
            "deposit": float(profile_row[0]) if profile_row[0] is not None else 0,
            "risk_pct": float(profile_row[1]),
            "leverage": float(profile_row[2]),
        }
        selected_groups = groups.load_groups(connection, user_id)
        symbols = signal_markets.symbols_for_groups(selected_groups)
        cursor.execute("SELECT signal_id,status,execution_state FROM user_trade_tracking WHERE telegram_user_id=%s", (user_id,))
        tracking_rows = cursor.fetchall()
        tracking_by_id = {int(r[0]): {'tracking_status': r[1], 'execution_state': r[2]} for r in tracking_rows}
        active_ids = [int(r[0]) for r in tracking_rows if r[1]=='active']
        try:
            fresh_balance = accounts.refresh_balance(connection, user_id)
            if fresh_balance is not None:
                profile['deposit'] = fresh_balance
        except accounts.AccountUnavailable:
            profile['balance_unavailable'] = True
        paid_until = access[0] if access else None
        has_paid_access = bool(paid_until and paid_until > datetime.now(timezone.utc))
        if has_paid_access:
            cursor.execute(PAID_SIGNALS_SQL, (user_id, symbols, active_ids))
        else:
            cursor.execute(TRIAL_SIGNALS_SQL, (user_id, symbols, active_ids, FREE_TRIAL_SIGNALS))
        rows = list(cursor.fetchall())
        for tracked_id in active_ids:
            if all(int(r[0]) != tracked_id for r in rows):
                cursor.execute(REQUESTED_SIGNAL_SQL, (user_id, tracked_id))
                tracked_row = cursor.fetchone()
                if tracked_row:
                    rows.insert(0, tracked_row)
        if signal_id and all(int(row[0]) != int(signal_id) for row in rows):
            # A notification can point to a valid signal older than the normal
            # 30-item history. Return it only when this user originally
            # received that signal; never expose arbitrary IDs.
            cursor.execute(REQUESTED_SIGNAL_SQL, (user_id, int(signal_id)))
            requested_row = cursor.fetchone()
            if requested_row:
                rows.insert(0, requested_row)
        lifecycle_by_id = {}
        signal_ids = [int(row[0]) for row in rows]
        if signal_ids:
            cursor.execute(
                """
                SELECT signal_id, status, entry_hit_at, tp1_hit_at, tp2_hit_at,
                       stop_hit_at, expired_at, cancelled_at, last_price, cancellation_reason
                FROM signal_lifecycle
                WHERE signal_id = ANY(%s)
                """,
                (signal_ids,),
            )
            lifecycle_by_id = {
                int(item[0]): {
                    "trade_status": item[1],
                    "entry_hit_at": item[2].isoformat() if item[2] else None,
                    "tp1_hit_at": item[3].isoformat() if item[3] else None,
                    "tp2_hit_at": item[4].isoformat() if item[4] else None,
                    "stop_hit_at": item[5].isoformat() if item[5] else None,
                    "expired_at": item[6].isoformat() if item[6] else None,
                    "cancelled_at": item[7].isoformat() if item[7] else None,
                    "last_price": float(item[8]) if item[8] is not None else None,
                    "cancellation_reason": item[9],
                }
                for item in cursor.fetchall()
            }
    return [attach_personal_sizing(
        {"id": row[0], "symbol": normalize_usdt_symbol(row[1]), "side": row[2], "confidence": float(row[3]),
         "price": float(row[4]) if row[4] is not None else None,
         "entry": float(row[5]) if row[5] is not None else None,
         "stop": float(row[6]) if row[6] is not None else None,
         "tp1": float(row[7]) if row[7] is not None else None,
         "tp2": float(row[8]) if row[8] is not None else None,
         "price_unit": float(row[9]) if row[9] is not None else None,
         "contract_size": float(row[10]) if row[10] is not None else None,
         "vol_unit": float(row[11]) if row[11] is not None else None,
         "min_vol": float(row[12]) if row[12] is not None else None,
         "max_vol": float(row[13]) if row[13] is not None else None,
         "max_leverage": float(row[14]) if row[14] is not None else None,
         "min_notional": float(row[15]) if row[15] is not None else None,
         "created_at": row[16].isoformat(),
         "source": row[17] or "scanner",
         "strategy": row[21] if len(row) > 21 else None,
         "reason": row[18],
         "regime": row[19],
         "timeframe": row[20] or ("15m" if row[17] == "spike" else "4h"),
         **tracking_by_id.get(int(row[0]), {"tracking_status": "none", "execution_state": "unverified"}),
         **lifecycle_by_id.get(int(row[0]), {
             "trade_status": "untracked", "entry_hit_at": None,
             "tp1_hit_at": None, "tp2_hit_at": None, "stop_hit_at": None,
             "expired_at": None, "last_price": None,
         })},
        profile,
    )
        for row in rows
    ]


@signals_api.get("/api/market/{symbol}")
def market(
    symbol: str,
    timeframe: str = "1h",
    at: Optional[int] = None,
    x_telegram_init_data: str = Header(default=""),
):
    user = get_user(x_telegram_init_data)
    rate_limiter.check("market", str(user["id"]), limit=60, window_seconds=60)
    normalized = symbol.upper().replace("_", "")
    if not normalized.endswith("USDT") or not normalized.isalnum():
        raise HTTPException(422, "Invalid symbol")
    intervals = {"15m": "15m", "1h": "1h", "4h": "4h", "1d": "1d"}
    if timeframe not in intervals:
        raise HTTPException(422, "Invalid timeframe")
    interval_seconds = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}[timeframe]
    if at is not None and (at < 1_577_836_800 or at > int(time.time()) + 60):
        raise HTTPException(422, "Invalid market time")
    bingx_interval = intervals[timeframe]
    contract_symbol = normalized[:-4] + "-USDT"
    end_seconds = min(int(time.time()), (at // interval_seconds + 60) * interval_seconds) if at else None
    cache_key = (contract_symbol, timeframe, end_seconds)
    with market_cache_lock:
        cached = market_cache.get(cache_key)
        if cached and cached[0] > time.monotonic() - 15:
            return cached[1]
    try:
        params = {"symbol": contract_symbol, "interval": bingx_interval, "limit": 180}
        if end_seconds is not None:
            params["endTime"] = end_seconds * 1000
        response = requests.get(
            "https://open-api.bingx.com/openApi/swap/v3/quote/klines",
            params=params,
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if int(payload.get("code", -1)) != 0:
            raise ValueError(str(payload.get("msg") or "BingX API error"))
        candles = []
        for row in payload.get("data") or []:
            if isinstance(row, dict):
                candle = {
                    "time": int(row["time"]) // 1000,
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": float(row.get("volume") or 0),
                }
            elif isinstance(row, list) and len(row) >= 6:
                candle = {
                    "time": int(row[0]) // 1000,
                    "open": float(row[1]),
                    "high": float(row[2]),
                    "low": float(row[3]),
                    "close": float(row[4]),
                    "volume": float(row[5]),
                }
            else:
                raise ValueError("unexpected BingX candle format")
            candles.append(candle)
        candles.sort(key=lambda candle: candle["time"])
        if not candles:
            raise ValueError("BingX returned no candles")
        with market_cache_lock:
            market_cache[cache_key] = (time.monotonic(), candles)
            if len(market_cache) > 100:
                oldest = min(market_cache, key=lambda key: market_cache[key][0])
                market_cache.pop(oldest, None)
        return candles
    except (requests.RequestException, ValueError, TypeError, IndexError) as exc:
        raise HTTPException(502, "BingX market data unavailable") from exc



class BingxCredentials(BaseModel):
    api_key: SecretStr
    api_secret: SecretStr

class TrackingUpdate(BaseModel):
    active: bool

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path in {'/api/bingx-account', '/api/bingx-demo-account'}:
        return JSONResponse(status_code=422, content={'detail':'Invalid API credentials'})
    from fastapi.exception_handlers import request_validation_exception_handler
    return await request_validation_exception_handler(request, exc)

@personal_api.post('/api/bingx-account')
def connect_bingx(payload: BingxCredentials, x_telegram_init_data: str = Header(default='')):
    user = get_user(x_telegram_init_data)
    require_database(x_telegram_init_data)
    if not DATABASE_URL:
        raise HTTPException(503, 'Account connection is unavailable in demo mode')
    uid = int(user['id'])
    rate_limiter.check('connect_account', str(uid), limit=4, window_seconds=60)
    api_key, secret = payload.api_key.get_secret_value().strip(), payload.api_secret.get_secret_value().strip()
    if not all(8 <= len(v) <= 256 and v.isascii() and not any(c.isspace() for c in v) for v in (api_key, secret)):
        raise HTTPException(422, 'Invalid API credentials')
    try:
        with db() as connection:
            accounts.connect_account(connection, uid, api_key, secret)
            return accounts.account_status(connection, uid)
    except accounts.AccountUnavailable:
        raise HTTPException(503, 'Could not connect BingX. Check read permissions or try again later.') from None

@personal_api.delete('/api/bingx-account')
def disconnect_bingx(x_telegram_init_data: str = Header(default='')):
    user = get_user(x_telegram_init_data)
    require_database(x_telegram_init_data)
    if not DATABASE_URL:
        raise HTTPException(503, 'Database unavailable')
    uid = int(user['id'])
    with db() as connection:
        connection.execute('DELETE FROM bingx_accounts WHERE telegram_user_id=%s', (uid,))
        connection.execute("UPDATE user_trade_tracking SET position_id=NULL,tp1_order_id=NULL,execution_state='unverified' WHERE telegram_user_id=%s AND status='active'", (uid,))
        connection.execute("UPDATE signal_update_deliveries SET status='sent',last_error='account_disconnected' WHERE telegram_user_id=%s AND event_type='tp1_filled' AND status IN ('pending','failed')", (uid,))
    return {'connected':False}


def _bingx_demo_user(init_data: str, action: str, limit: int) -> int:
    user = get_user(init_data)
    require_database(init_data)
    if not DATABASE_URL:
        raise HTTPException(503, 'BingX Demo requires a signed Telegram session and a database')
    uid = int(user['id'])
    rate_limiter.check(action, str(uid), limit=limit, window_seconds=60)
    return uid


@personal_api.get('/api/bingx-demo-account')
def bingx_demo_balance(x_telegram_init_data: str = Header(default='')):
    uid = _bingx_demo_user(x_telegram_init_data, 'bingx_demo_balance', 8)
    with db() as connection:
        return bingx_demo.status(connection, uid)


@personal_api.post('/api/bingx-demo-account')
def bingx_demo_connect(payload: BingxCredentials, x_telegram_init_data: str = Header(default='')):
    uid = _bingx_demo_user(x_telegram_init_data, 'bingx_demo_connect', 4)
    key, secret = payload.api_key.get_secret_value().strip(), payload.api_secret.get_secret_value().strip()
    if not all(8 <= len(value) <= 256 and all(33 <= ord(char) <= 126 for char in value)
               for value in (key, secret)):
        # Restrict the header credential to visible ASCII without control characters.
        raise HTTPException(422, 'Invalid API credentials')
    try:
        with db() as connection:
            return bingx_demo.connect(connection, uid, key, secret)
    except bingx_demo.DemoBalanceUnavailable:
        raise HTTPException(503, 'Could not verify the BingX Demo balance') from None


@personal_api.delete('/api/bingx-demo-account')
def bingx_demo_disconnect(x_telegram_init_data: str = Header(default='')):
    uid = _bingx_demo_user(x_telegram_init_data, 'bingx_demo_disconnect', 4)
    with db() as connection:
        return bingx_demo.disconnect(connection, uid)


@personal_api.patch('/api/signals/{signal_id}/tracking')
def update_tracking(signal_id: int, payload: TrackingUpdate, x_telegram_init_data: str = Header(default='')):
    user = get_user(x_telegram_init_data)
    require_database(x_telegram_init_data)
    if not DATABASE_URL:
        raise HTTPException(503, 'Tracking is unavailable in demo mode')
    uid = int(user['id'])
    rate_limiter.check('tracking', str(uid), limit=30, window_seconds=60)
    try:
        with db() as connection:
            result = tracking.set_tracking(connection, uid, signal_id, payload.active)
        return result
    except tracking.TrackingError as exc:
        raise HTTPException(409, str(exc)) from None


app.include_router(personal_api)
app.include_router(profile_api)
app.include_router(billing_api)
app.include_router(signals_api)
