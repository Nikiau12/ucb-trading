import hashlib
import hmac
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from miniapp import app as miniapp


ROOT_DIR = Path(__file__).resolve().parents[1]


def test_api_domains_keep_each_existing_route_once():
    expected = {
        "profile_api": {"/api/me", "/api/settings"},
        "billing_api": {
            "/api/bingx-referral", "/api/payment-instructions", "/api/payment",
        },
        "signals_api": {"/api/signals", "/api/market/{symbol}"},
    }
    for router_name, paths in expected.items():
        router = getattr(miniapp, router_name)
        assert {route.path for route in router.routes} == paths
        for path in paths:
            assert sum(route.path == path for route in router.routes) == 1
            assert path in miniapp.app.openapi()["paths"]


def _signed_init_data(
    token: str,
    user: dict,
    auth_date: Optional[int] = None,
) -> str:
    values = {
        "auth_date": str(auth_date or int(time.time())),
        "user": json.dumps(user, separators=(",", ":")),
    }
    data_check_string = "\n".join(f"{key}={values[key]}" for key in sorted(values))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    values["hash"] = hmac.new(
        secret,
        data_check_string.encode(),
        hashlib.sha256,
    ).hexdigest()
    return urlencode(values)


@pytest.fixture
def demo_client(monkeypatch):
    monkeypatch.setattr(miniapp, "BOT_TOKEN", "")
    monkeypatch.setattr(miniapp, "DATABASE_URL", "")
    monkeypatch.setattr(miniapp, "DEMO_MODE", True)
    with TestClient(miniapp.app) as client:
        yield client


def test_demo_profile_and_signal_history_are_available(demo_client):
    profile = demo_client.get("/api/me")
    signals = demo_client.get("/api/signals")

    assert profile.status_code == 200
    assert profile.json()["first_name"] == "Nikita"
    assert profile.json()["trial_left"] == 3
    assert profile.json()["signal_markets"] == ["BTC_USDT", "ETH_USDT", "SOL_USDT", "DOT_USDT", "SUI_USDT"]
    assert signals.status_code == 200
    assert {item["symbol"] for item in signals.json()} == {
        "BTC_USDT",
        "ETH_USDT",
        "SOL_USDT",
    }
    assert all(item["sizing"]["risk_usdt"] == pytest.approx(4.0) for item in signals.json())


def test_informational_alert_is_visible_without_fabricated_position_size():
    alert = {"id": 91, "source": "spike", "symbol": "ETH_USDT", "price": 3500,
             "entry": 3500, "stop": None, "tp1": None}
    result = miniapp.attach_personal_sizing(alert, {"deposit": 300, "risk_pct": 1, "leverage": 10})
    assert result["id"] == 91
    assert result["sizing"] is None
    assert "NOT IN ('spike', 'smc', 'listing')" not in miniapp.REQUESTED_SIGNAL_SQL


def test_dark_theme_and_alert_filters_are_wired():
    root = ROOT_DIR / "miniapp" / "static"
    html = (root / "index.html").read_text()
    js = (root / "app.js").read_text()
    dark = (root / "home-dark.css").read_text()
    assert 'home-dark.css' in html
    assert 'data-filter="SCALP"' not in html
    assert 'data-filter="SMC"' not in html
    assert 'data-filter="LISTING"' in html
    assert '#alert-body' in js
    assert "signals.filter(signal=>isUsdtPair(signal.symbol)" in js
    assert "#101722" in js
    assert "--bg:#0b1019" in dark


def test_brand_credit_is_inside_app_and_localized():
    root = ROOT_DIR / "miniapp" / "static"
    html = (root / "index.html").read_text()
    js = (root / "app.js").read_text()
    css = (root / "home-dark.css").read_text()
    assert 'class="brand-credit" data-i18n="brandCredit"' in html
    assert html.index('data-target="settings"') < html.index('class="brand-credit"') < html.index("</nav>")
    assert "ru:'Mini App разработано диджитал бюро YO!BIG'" in js
    assert "YoBig" not in html + js
    assert all(f"{lang}:" in js.split("const brandCredits={", 1)[1].split("};", 1)[0]
               for lang in ("en", "ru", "de", "fr", "es"))
    assert ".home-light .brand-credit" in css


@pytest.mark.parametrize("requested_symbol", ["HBAR_USDT", "BTC_USDT"])
def test_requested_old_signal_is_added_only_through_user_access(
    monkeypatch, requested_symbol,
):
    now = datetime.now(timezone.utc)
    recent = (
        14050, "BTC_USDT", "LONG", 0.8, 65000, 64800, 63800, 66200, 67500,
        0.1, 1, 1, 1, 1000, 50, 5, now, "scanner", "", "", "4h",
    )
    requested = (
        13988, requested_symbol, "SHORT", 0.82, 0.19, 0.194, 0.202, 0.186, 0.178,
        0.0001, 1, 1, 1, 1000, 20, 5, now, "scanner", "", "", "4h",
    )

    class Cursor:
        def __init__(self):
            self.one = None
            self.many = []
            self.requested_params = None

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def execute(self, query, params=None):
            self.one, self.many = None, []
            if "SELECT paid_until" in query:
                self.one = None
            elif "SELECT deposit, risk_pct, leverage" in query:
                self.one = (400, 1, 10)
            elif query == miniapp.TRIAL_SIGNALS_SQL:
                assert params[1] == ["BTC_USDT", "ETH_USDT", "SOL_USDT", "DOT_USDT", "SUI_USDT"]
                self.many = [recent]
            elif query == miniapp.REQUESTED_SIGNAL_SQL:
                self.requested_params = params
                self.one = requested
            elif "FROM signal_lifecycle" in query:
                self.many = [
                    (13988, "cancelled_before_entry", None, None, None, None, None, now,
                     0.205, "stop_without_confirmed_entry"),
                    (14050, "waiting_entry", None, None, None, None, None, None, 65000, None),
                ]
            return self

        def fetchone(self):
            return self.one

        def fetchall(self):
            return self.many

    cursor = Cursor()

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def cursor(self):
            return cursor

    monkeypatch.setattr(miniapp, "DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(miniapp, "get_user", lambda _data: {"id": 42})
    monkeypatch.setattr(miniapp, "require_database", lambda _data: None)
    monkeypatch.setattr(miniapp, "db", lambda: Connection())
    monkeypatch.setattr(miniapp.groups, "load_groups", lambda *_args: None)
    monkeypatch.setattr(miniapp.accounts, "refresh_balance", lambda *_args: None)

    client = TestClient(miniapp.app)
    response = client.get(
        "/api/signals?signal_id=13988",
        headers={"X-Telegram-Init-Data": "signed"},
    )
    client.close()
    assert response.status_code == 200
    result = response.json()

    assert [item["id"] for item in result] == [13988, 14050]
    assert result[0]["symbol"] == requested_symbol
    assert result[0]["trade_status"] == "cancelled_before_entry"
    assert result[0]["cancellation_reason"] == "stop_without_confirmed_entry"
    assert result[0]["tracking_status"] == "none"
    assert result[1]["trade_status"] == "waiting_entry"
    assert cursor.requested_params == (42, 13988)


def test_asset_icon_proxy_uses_bingx_cdn_and_browser_cache(demo_client, monkeypatch):
    calls = []
    png = b"\x89PNG\r\n\x1a\n" + b"safe-icon"

    class IconResponse:
        status_code = 200
        content = png
        headers = {"Content-Type": "image/png"}

        def raise_for_status(self):
            return None

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return IconResponse()

    miniapp._download_bingx_icon.cache_clear()
    monkeypatch.setattr(miniapp.requests, "get", fake_get)

    response = demo_client.get("/api/asset-icon/SUI")

    assert response.status_code == 200
    assert response.content == png
    assert response.headers["content-type"].startswith("image/png")
    assert "max-age=86400" in response.headers["cache-control"]
    assert calls[0][0] == "https://static-app.bb-os.com/icon/SUI.png"


@pytest.mark.parametrize(
    ("symbol", "icon_name"),
    [("1000BONK", "BONK"), ("10000SATS", "SATS"), ("AERO", "aero"), ("PLAYSOUT", "PlaysOut")],
)
def test_asset_icon_aliases_match_bingx_catalog(symbol, icon_name):
    assert miniapp._asset_icon_name(symbol) == icon_name


def test_asset_icon_proxy_rejects_hostile_symbols(demo_client):
    response = demo_client.get("/api/asset-icon/%3Cscript%3E")
    assert response.status_code == 422


def test_personal_signal_sizing_uses_contract_rules_and_exchange_leverage_limit():
    signal = {
        "side": "LONG",
        "entry": 100.0,
        "stop": 95.0,
        "tp1": 110.0,
        "tp2": 120.0,
        "contract_size": 0.1,
        "vol_unit": 1,
        "min_vol": 1,
        "max_vol": 100,
        "max_leverage": 20,
    }
    profile = {"deposit": 100.0, "risk_pct": 1.0, "leverage": 50.0}

    payload = miniapp.attach_personal_sizing(signal, profile)

    assert payload["sizing"]["contract_vol"] == 2
    assert payload["sizing"]["risk_usdt"] == pytest.approx(1.0)
    assert payload["sizing"]["position_usdt"] == pytest.approx(20.0)
    assert payload["sizing"]["effective_leverage"] == 20
    assert payload["sizing"]["margin_usdt"] == pytest.approx(1.0)
    assert payload["sizing"]["tp1_profit_usdt"] == pytest.approx(1.0)
    assert payload["sizing"]["tp2_profit_usdt"] == pytest.approx(2.0)
    assert payload["sizing"]["total_profit_usdt"] == pytest.approx(3.0)
    assert payload["sizing"]["tradable"] is True


def test_personal_signal_profit_uses_short_direction_and_target_allocations():
    signal = {
        "side": "SHORT",
        "entry": 100.0,
        "stop": 105.0,
        "tp1": 90.0,
        "tp2": 80.0,
        "contract_size": 0.1,
        "vol_unit": 1,
        "min_vol": 1,
        "max_vol": 100,
    }
    profile = {"deposit": 100.0, "risk_pct": 1.0, "leverage": 10.0}

    payload = miniapp.attach_personal_sizing(signal, profile)

    assert payload["sizing"]["tp1_profit_usdt"] == pytest.approx(1.0)
    assert payload["sizing"]["tp2_profit_usdt"] == pytest.approx(2.0)
    assert payload["sizing"]["total_profit_usdt"] == pytest.approx(3.0)


def test_personal_signal_sizing_rejects_bingx_minimum_notional():
    signal = {
        "entry": 1.0,
        "stop": 0.9,
        "contract_size": 1.0,
        "vol_unit": 0.1,
        "min_vol": 0.1,
        "min_notional": 5.0,
    }
    profile = {"deposit": 10.0, "risk_pct": 1.0, "leverage": 10.0}

    payload = miniapp.attach_personal_sizing(signal, profile)

    assert payload["sizing"]["qty"] == 0
    assert "position_below_min_notional" in payload["sizing"]["errors"]
    assert payload["sizing"]["tradable"] is False


def test_miniapp_imports_from_railway_service_root():
    result = subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=ROOT_DIR / "miniapp",
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_railway_deployment_requires_live_health_endpoint():
    config = json.loads((ROOT_DIR / "miniapp" / "railway.json").read_text())

    assert config["deploy"]["healthcheckPath"] == "/health"
    assert config["deploy"]["healthcheckTimeout"] == 60


def test_settings_validation_rejects_unsupported_values(demo_client):
    bad_language = demo_client.patch("/api/settings", json={"language": "xx"})
    bad_margin = demo_client.patch("/api/settings", json={"margin": "unsupported"})

    assert bad_language.status_code == 422
    assert bad_margin.status_code == 422


def test_market_endpoint_validates_input_before_external_request(demo_client):
    bad_symbol = demo_client.get("/api/market/BTC-EUR")
    bad_timeframe = demo_client.get("/api/market/BTC_USDT?timeframe=5m")
    bad_time = demo_client.get(f"/api/market/BTC_USDT?timeframe=4h&at={int(time.time()) + 3600}")

    assert bad_symbol.status_code == 422
    assert bad_timeframe.status_code == 422
    assert bad_time.status_code == 422


def test_market_endpoint_normalizes_bingx_candles(demo_client, monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "code": 0,
                "msg": "",
                "data": [
                    {"time": 8_000, "open": "2", "high": "3", "low": "1", "close": "2.5", "volume": "5"},
                    {"time": 4_000, "open": "1", "high": "2", "low": "0.5", "close": "1.5", "volume": "4"},
                ],
            }

    captured = {}

    def fake_get(url, params, timeout):
        captured.update({"url": url, "params": params, "timeout": timeout})
        return Response()

    monkeypatch.setattr(miniapp.requests, "get", fake_get)
    with miniapp.market_cache_lock:
        miniapp.market_cache.clear()
    response = demo_client.get("/api/market/BTC_USDT?timeframe=4h")

    assert response.status_code == 200
    assert captured["url"] == "https://open-api.bingx.com/openApi/swap/v3/quote/klines"
    assert captured["params"] == {"symbol": "BTC-USDT", "interval": "4h", "limit": 180}
    assert [row["time"] for row in response.json()] == [4, 8]


def test_market_endpoint_accepts_bingx_array_candles(demo_client, monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"code": 0, "data": [[8_000, "2", "3", "1", "2.5", "5"]]}

    monkeypatch.setattr(miniapp.requests, "get", lambda *args, **kwargs: Response())
    with miniapp.market_cache_lock:
        miniapp.market_cache.clear()
    response = demo_client.get("/api/market/ETH_USDT?timeframe=1d")
    assert response.status_code == 200
    assert response.json()[0] == {
        "time": 8, "open": 2.0, "high": 3.0, "low": 1.0,
        "close": 2.5, "volume": 5.0,
    }


def test_market_endpoint_fetches_historical_window_separately(demo_client, monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"code": 0, "data": [[8_000, "2", "3", "1", "2.5", "5"]]}

    calls = []

    def fake_get(_url, *, params, **_kwargs):
        calls.append(params)
        return Response()

    monkeypatch.setattr(miniapp.requests, "get", fake_get)
    with miniapp.market_cache_lock:
        miniapp.market_cache.clear()
    at = int(time.time()) - 200 * 14400
    latest = demo_client.get("/api/market/SOL_USDT?timeframe=4h")
    historical = demo_client.get(f"/api/market/SOL_USDT?timeframe=4h&at={at}")
    repeat = demo_client.get(f"/api/market/SOL_USDT?timeframe=4h&at={at}")

    assert latest.status_code == historical.status_code == repeat.status_code == 200
    assert len(calls) == 2
    assert "endTime" not in calls[0]
    assert calls[1]["endTime"] == (at // 14400 + 60) * 14400 * 1000


def test_chart_recovers_from_transient_error_and_returns_unique_candles(demo_client, monkeypatch):
    calls = []
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"code": 0, "data": [[8000, 2, 3, 1, 2, 5], [8000, 2, 3, 1, 2.5, 7]]}

    def get(*args, **kwargs):
        calls.append(kwargs["params"]["symbol"])
        if len(calls) == 1:
            raise miniapp.requests.Timeout()
        return Response()

    monkeypatch.setattr(miniapp.requests, "get", get)
    miniapp.market_cache.clear()
    rows = demo_client.get("/api/market/ETH_USDT?timeframe=4h").json()
    assert calls == ["ETH-USDT", "ETH-USDT"]
    assert len(rows) == 1 and rows[0]["close"] == 2.5


@pytest.mark.parametrize("data", [[{}], [[8000, 2, 3, 1, "NaN", 5]], []])
def test_bad_chart_data_never_reaches_cache(demo_client, monkeypatch, data):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"code": 0, "data": data}

    monkeypatch.setattr(miniapp.requests, "get", lambda *args, **kwargs: Response())
    miniapp.market_cache.clear()
    assert demo_client.get("/api/market/ETH_USDT?timeframe=4h").status_code == 502
    assert not miniapp.market_cache


def test_bingx_timeout_returns_502_without_blocking_another_market(
    demo_client, monkeypatch,
):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "code": 0,
                "data": [[8_000, "2", "3", "1", "2.5", "5"]],
            }

    def fake_get(_url, *, params, **_kwargs):
        if params["symbol"] == "BTC-USDT":
            raise miniapp.requests.Timeout("temporary exchange outage")
        return Response()

    monkeypatch.setattr(miniapp.requests, "get", fake_get)
    with miniapp.market_cache_lock:
        miniapp.market_cache.clear()

    unavailable = demo_client.get("/api/market/BTC_USDT?timeframe=4h")
    available = demo_client.get("/api/market/ETH_USDT?timeframe=4h")

    assert unavailable.status_code == 502
    assert unavailable.json() == {"detail": "BingX market data unavailable"}
    assert available.status_code == 200
    assert available.json()[0]["close"] == 2.5


def test_telegram_init_data_signature_is_verified(monkeypatch):
    token = "123456:test-token"
    user = {"id": 42, "first_name": "Nikita", "language_code": "en"}
    monkeypatch.setattr(miniapp, "BOT_TOKEN", token)

    assert miniapp.telegram_user(_signed_init_data(token, user)) == user


def test_invalid_or_expired_telegram_init_data_is_rejected(monkeypatch):
    token = "123456:test-token"
    user = {"id": 42, "first_name": "Nikita"}
    monkeypatch.setattr(miniapp, "BOT_TOKEN", token)

    invalid = _signed_init_data(token, user) + "broken"
    expired = _signed_init_data(token, user, auth_date=int(time.time()) - 90_000)

    with pytest.raises(HTTPException) as invalid_error:
        miniapp.telegram_user(invalid)
    with pytest.raises(HTTPException) as expired_error:
        miniapp.telegram_user(expired)

    assert invalid_error.value.status_code == 401
    assert expired_error.value.status_code == 401


def test_missing_telegram_auth_is_rejected_outside_demo(monkeypatch):
    monkeypatch.setattr(miniapp, "BOT_TOKEN", "")
    monkeypatch.setattr(miniapp, "DATABASE_URL", "")
    monkeypatch.setattr(miniapp, "DEMO_MODE", False)

    with pytest.raises(HTTPException) as error:
        miniapp.telegram_user("")

    assert error.value.status_code == 401


def test_security_headers_are_present(demo_client):
    response = demo_client.get("/")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors" in response.headers["content-security-policy"]
    assert response.headers["referrer-policy"] == "no-referrer"


def test_health_and_prometheus_metrics_are_available(demo_client, monkeypatch):
    monkeypatch.setenv("METRICS_TOKEN", "metrics-secret")
    health = demo_client.get("/health")
    demo_client.get("/api/me")
    metrics = demo_client.get("/metrics")

    assert health.status_code == 200
    assert health.json() == {"ok": True}
    assert "scanner" not in health.json()
    assert demo_client.get("/api/me").json()["scanner_live"] is False
    assert metrics.status_code == 401
    metrics = demo_client.get(
        "/metrics",
        headers={"Authorization": "Bearer metrics-secret"},
    )
    assert metrics.status_code == 200
    assert "ucb_app_uptime_seconds" in metrics.text
    assert 'path="/api/me",status="200"' in metrics.text


def test_health_returns_503_when_production_database_is_unavailable(monkeypatch):
    monkeypatch.setattr(miniapp, "DATABASE_URL", "postgresql://unavailable")
    monkeypatch.setattr(
        miniapp.psycopg,
        "connect",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("database unavailable")),
    )

    response = miniapp.health()

    assert response.status_code == 503
    assert json.loads(response.body) == {"ok": False}


def test_signed_session_without_database_returns_503(monkeypatch):
    token = "123456:test-token"
    user = {"id": 42, "first_name": "Nikita", "language_code": "en"}
    monkeypatch.setattr(miniapp, "BOT_TOKEN", token)
    monkeypatch.setattr(miniapp, "DATABASE_URL", "")
    monkeypatch.setattr(miniapp, "DEMO_MODE", True)
    init_data = _signed_init_data(token, user)
    with TestClient(miniapp.app) as client:
        profile = client.get("/api/me", headers={"X-Telegram-Init-Data": init_data})
        signals = client.get("/api/signals", headers={"X-Telegram-Init-Data": init_data})

    assert profile.status_code == 503
    assert signals.status_code == 503
    assert "400.0" not in profile.text
    assert "BTC_USDT" not in signals.text


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("BTC_USDT", "BTC_USDT"),
        ("eth/usdt", "ETH_USDT"),
        ("sol-usdt:usdt", "SOL_USDT"),
        ("BTC_EUR", None),
    ],
)
def test_usdt_symbol_normalization(value, expected):
    assert miniapp.normalize_usdt_symbol(value) == expected


def test_payment_screen_stays_open_until_a_verified_hash():
    root = ROOT_DIR / "miniapp" / "static"
    html = (root / "index.html").read_text()
    script = (root / "app.js").read_text()

    assert 'id="payment-panel"' in html
    assert 'id="payment-copy"' in html
    assert 'id="payment-hash"' in html
    assert 'id="payment-retry"' in html
    assert 'data-i18n="accessOpen"' in html
    assert "Доступ открыт" in script or "accessOpen:'Доступ открыт'" in script
    assert "tg?.close()" not in script
    assert "access_open!==true" in script
    assert "showPaymentError" in script
    assert "showPaymentSuccess" in script


def test_remaining_interface_gaps_are_in_the_mini_app():
    root = ROOT_DIR / "miniapp" / "static"
    html = (root / "index.html").read_text()
    script = (root / "app.js").read_text()
    css = (root / "styles.css").read_text()

    assert "width:390px" not in css
    assert "right:24px" not in css
    assert 'id="subscription-title"' in html
    assert 'src="/static/ucb-logo.png?v=20261029-1"' in html
    assert (root / "ucb-logo.png").exists()
    assert "brand-mark span" not in css
    assert 'id="chart-skeleton"' in html
    assert 'id="chart-frame"' in html
    assert 'class="chart-section home-btc-chart"' in html
    assert 'id="major-market-list"' in html
    assert html.index('class="chart-section home-btc-chart"') < html.index('id="plan-empty"')
    for timeframe in ("15m", "1h", "4h", "1d"):
        assert f'data-timeframe="{timeframe}"' in html
    assert 'id="payment-sheet"' in html
    assert 'data-i18n="sizeDisclaimer"' in html
    assert 'data-i18n="hello"' not in html
    assert "исполнен" not in html
    assert "executionPlan" not in html
    assert "/paid" not in html
    assert "font:16px/1.45" in css
    assert "min-height:44px" in css
    assert "chart-skeleton" in css
    assert "activeMarketSymbols" in script and "profile.signal_markets" in script
    assert "signal-row" in script
    assert "scannerSilent" in script
    assert "lastScan" in script
    assert "paymentWaiting" in script
    assert "paymentMismatch" in script
    assert "accessOpenUntil" in script
    assert "confidenceLabel(signal)" in script and "confidenceNote" in script
    assert "coincap.io" not in script
    assert "lucide" not in script
    assert "unpkg.com/lucide" not in html
    assert 'id="payment-state"' in html
    assert 'id="language"' in html
    assert "trade-levels" not in css
    assert "level-line" not in css
    assert "signal_id" in script
    assert "setHeaderColor?.('#0b1019')" in script
    assert "MainButton" not in script
    assert "setupClipboard" not in script
    assert "riskUsdt/distance" not in script
    assert "filterEmpty" in script
    assert "saveFailed" in script
    assert "const previous=language" in script
    assert "position_below_min_contract" in script
    assert "const HOME_CHART_SYMBOL='BTC_USDT'" in script
    assert "chartFollowsSelectedSignal" in script
    assert "function chartContext()" in script
    assert "activeMarketSymbols().map(symbol=>" in script
    assert "renderMajorMarkets" in script
    assert "waitingSetup" in script
    assert "settingsAccessCopy" in script
    assert "pay.hidden=paid" in script


def test_bingx_chart_restores_lightweight_design_with_touch_navigation():
    root = ROOT_DIR / "miniapp" / "static"
    html = (root / "index.html").read_text()
    script = (root / "app.js").read_text()
    css = (root / "home-light.css").read_text()

    assert "lightweight-charts@4.2.2" in html
    assert "echarts" not in html
    assert 'id="chart-expand"' not in html
    assert 'id="chart-zoom-in"' not in html
    assert 'id="chart-zoom-out"' not in html
    assert "function resizeChart(" in script
    assert "function chartDataMatchesSignal(" in script
    assert "function historicalChartTime(" in script
    assert "if(request!==chartRequest)return" in script
    assert "LightweightCharts.createChart" in script
    assert "function chartPriceFormat(" in script
    assert "priceScale('right').applyOptions({autoScale:true})" in script
    assert "pinch:true" in script
    assert "horzTouchDrag:true" in script
    assert "getVisibleLogicalRange()" in script
    assert "setVisibleLogicalRange(visible)" in script
    assert "touch-action:none" in css
    assert ".chart-section.chart-expanded" not in css


def test_unverified_payment_hash_does_not_open_access(monkeypatch):
    token = "123456:test-token"
    user = {"id": 42, "first_name": "Nikita", "language_code": "en"}
    settled = []
    monkeypatch.setattr(miniapp, "BOT_TOKEN", token)
    monkeypatch.setattr(miniapp, "DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(miniapp, "DEMO_MODE", False)
    monkeypatch.setattr(miniapp, "PAYMENT_WALLET", "TWallet")
    monkeypatch.setattr(miniapp, "_open_invoice_amount", lambda _user_id: "29.99")
    monkeypatch.setattr(
        miniapp,
        "_verify_tx",
        lambda *_args, **_kwargs: {"ok": False, "reason": "not_found"},
    )
    monkeypatch.setattr(miniapp, "_settle_tx", lambda **kwargs: settled.append(kwargs))
    init_data = _signed_init_data(token, user)
    denied = miniapp.claim_payment(
        miniapp.PaymentClaim(tx_hash="ab" * 32),
        x_telegram_init_data=init_data,
    )

    assert denied.status_code == 422
    assert json.loads(denied.body)["ok"] is False
    assert json.loads(denied.body)["access_open"] is False
    assert settled == []
    with pytest.raises(ValidationError):
        miniapp.PaymentClaim(tx_hash="not-a-hash")
    assert settled == []


def test_verified_payment_opens_access_on_the_same_contract(monkeypatch):
    token = "123456:test-token"
    user = {"id": 42, "first_name": "Nikita", "language_code": "en"}
    monkeypatch.setattr(miniapp, "BOT_TOKEN", token)
    monkeypatch.setattr(miniapp, "DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(miniapp, "DEMO_MODE", False)
    monkeypatch.setattr(miniapp, "PAYMENT_WALLET", "TWallet")
    monkeypatch.setattr(miniapp, "_open_invoice_amount", lambda _user_id: "29.99")
    monkeypatch.setattr(
        miniapp,
        "_verify_tx",
        lambda *_args, **_kwargs: {"ok": True, "paid_amount": "29.99"},
    )
    monkeypatch.setattr(
        miniapp,
        "_settle_tx",
        lambda **_kwargs: {"ok": True, "paid_until": 1_800_000_000},
    )
    init_data = _signed_init_data(token, user)
    opened = miniapp.claim_payment(
        miniapp.PaymentClaim(tx_hash="cd" * 32),
        x_telegram_init_data=init_data,
    )

    assert opened["access_open"] is True


def test_demo_payment_cannot_grant_access(demo_client):
    response = demo_client.post("/api/payment", json={"tx_hash": "ab" * 32})

    assert response.status_code == 503
    assert response.json().get("access_open") is not True
