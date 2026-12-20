import asyncio
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from aiogram.filters import StateFilter
from fastapi.testclient import TestClient


# bot_mexc validates the token while constructing the aiogram Bot. No network
# request is made; the value is isolated to the test process.
os.environ["TELEGRAM_BOT_TOKEN"] = "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi"
os.environ["DATABASE_URL"] = ""

from core import config as bot_config  # noqa: E402

# Other test modules may have imported core.config before this file is
# collected. Update the already-cached module as well as the environment.
bot_config.TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
bot_config.DATABASE_URL = ""

import bot_mexc as bot  # noqa: E402
from core.access_manager import AccessManager  # noqa: E402
from miniapp import app as miniapp  # noqa: E402
from miniapp.signal_markets import SIGNAL_SYMBOLS, symbols_for_groups  # noqa: E402


class FakeSentMessage:
    def __init__(self, text):
        self.text = text
        self.edits = []

    async def edit_text(self, text, **_kwargs):
        self.text = text
        self.edits.append(text)


class FakeMessage:
    def __init__(self, text, user_id=4242):
        self.text = text
        self.chat = SimpleNamespace(id=user_id)
        self.from_user = SimpleNamespace(id=user_id)
        self.message_id = len(text)
        self.replies = []

    async def reply(self, text, **kwargs):
        sent = FakeSentMessage(text)
        sent.kwargs = kwargs
        self.replies.append(sent)
        return sent


class FakeState:
    def __init__(self):
        self.value = None

    async def set_state(self, value):
        self.value = value

    async def clear(self):
        self.value = None


def test_scanner_alert_has_an_id_specific_mini_app_button(monkeypatch):
    sent = []
    granted = []
    saved = []

    async def deliver(chat_id, text, **kwargs):
        sent.append((chat_id, text, kwargs))
        return True

    monkeypatch.setattr(bot, "MINI_APP_URL", "https://example.test/app")
    monkeypatch.setattr(bot.notifier, "active_users", ["123"])
    monkeypatch.setattr(bot.notifier, "send_message_to_user", deliver)
    monkeypatch.setattr(bot.st, "cooldown_ready", lambda *_args: True)
    monkeypatch.setattr(bot.st, "save_alert_signal", lambda **payload: saved.append(payload) or 88)
    monkeypatch.setattr(bot.st, "grant_signal_access", lambda *args: granted.append(args))
    monkeypatch.setattr(bot.st, "should_persist_sent_marker", lambda count: count > 0)
    monkeypatch.setattr(bot.st, "mark_cooldown", lambda *_args: None)
    monkeypatch.setattr(bot, "get_lang", lambda _user_id: "ru")

    count = asyncio.run(bot._deliver_localized(
        "listing", "ETH_listing", 60, lambda _lang: "Листинг ETH",
        alert={"symbol": "ETH_USDT", "source": "listing", "side": "LONG",
               "confidence": 0.8, "price": 3500, "timeframe": "15m"},
    ))
    assert count == 1
    assert len(saved) == 1
    assert granted == [(123, 88)]
    button = sent[0][2]["reply_markup"].inline_keyboard[0][0]
    assert button.web_app.url == "https://example.test/app?signal_id=88"


def _actionable_plan():
    return {
        "symbol": "BTC_USDT",
        "price": 100,
        "lev": 10,
        "margin": "cross",
        "trend": {},
        "levels": {},
        "primary": {
            "side": "long",
            "confidence": 0.8,
            "entry": 100,
            "stop": 95,
            "tps": [{"price": 105, "pct": 0.5}, {"price": 110, "pct": 0.5}],
            "qty": 0.6,
            "risk_usdt": 3,
            "margin_need": 6,
            "reasons": [],
        },
    }


def test_five_markets_do_not_restore_other_members_of_an_enabled_group():
    assert SIGNAL_SYMBOLS == ("BTC_USDT", "ETH_USDT", "SOL_USDT", "DOT_USDT", "SUI_USDT")
    assert symbols_for_groups(["l1", "meme"]) == ["DOT_USDT", "SUI_USDT"]
    assert symbols_for_groups([]) == []


def test_admin_access_bypass_can_exclude_one_exact_user(monkeypatch):
    monkeypatch.setattr(bot, "ADMIN_CHAT_IDS", {"111", "222"})
    monkeypatch.setattr(bot, "ADMIN_ACCESS_EXCLUDED_IDS", {"111"})

    assert bot.is_admin(111) is False
    assert bot.is_admin(222) is True
    assert bot.is_admin(333) is False


def test_complete_new_user_trial_and_payment_journey(monkeypatch, tmp_path):
    settings = {"language": "en", "deposit": None, "risk_pct": 1.0, "lev": 10.0, "margin": "cross"}
    granted_signals = []
    monkeypatch.setattr(bot.notifier, "active_users", set())
    manager = AccessManager(
        str(tmp_path / "access.json"),
        free_trial_signals=5,
        paid_access_hours=24 * 30,
        payment_address="TTestWallet",
        payment_amount="29.99",
        payment_network="TRC20",
    )
    manager.trial_cooldown_seconds = 0

    monkeypatch.setattr(bot.snap, "top_symbols_by_market_cap", lambda _limit: pytest.fail("No cap ranking"))
    monkeypatch.setattr(bot.st, "refresh_user_balance", lambda _uid: None)
    monkeypatch.setattr(bot.st, "user_accepts_symbol", lambda *_args: True)
    monkeypatch.setattr(bot, "access_manager", manager)
    monkeypatch.setattr(bot.st, "get_user_settings", lambda _user_id: dict(settings))
    monkeypatch.setattr(bot.st, "set_user_lang", lambda _user_id, value: settings.update(language=value))
    monkeypatch.setattr(bot.st, "set_user_setting", lambda _user_id, key, value: settings.update({key: value}))
    monkeypatch.setattr(bot.st, "language_is_chosen", lambda _user_id: True)
    monkeypatch.setattr(bot.st, "save_signal", lambda *_args, **_kwargs: 77)
    monkeypatch.setattr(bot.st, "grant_signal_access", lambda user_id, signal_id: granted_signals.append((user_id, signal_id)))
    monkeypatch.setattr(bot.snap, "build_group_snapshot", lambda _symbol: {"symbol": "BTC_USDT"})
    monkeypatch.setattr(bot.core_plan, "make_plan", lambda *_args, **_kwargs: _actionable_plan())
    monkeypatch.setattr(bot, "render_telegram_plan", lambda *_args, **_kwargs: "EXECUTABLE SIGNAL")
    monkeypatch.setattr(bot, "render_auto_alert", lambda *_args, **_kwargs: "EXECUTABLE SIGNAL")
    monkeypatch.setattr(bot, "render_setup", lambda *_args, **_kwargs: "EXECUTABLE SIGNAL")
    monkeypatch.setattr(bot, "is_admin", lambda _chat_id: False)
    async def _menu_button(*_args, **_kwargs):
        return True

    monkeypatch.setattr(bot, "ADMIN_CHAT_IDS", set())
    monkeypatch.setattr(bot.bot_instance, "set_chat_menu_button", _menu_button)
    monkeypatch.setattr(bot.bot_instance, "set_my_commands", _menu_button)
    monkeypatch.setattr(
        bot.payment_verifier,
        "verify",
        lambda tx_hash: {"ok": True, "tx_hash": tx_hash, "paid_amount": "29.99", "from": "TUser"},
    )

    async def journey():
        state = FakeState()
        start = FakeMessage("/start")
        await bot.cmd_start(start, state)
        assert state.value == bot.DepositSetup.waiting_for_amount
        assert "4242" in bot.notifier.active_users
        assert start.replies

        deposit = FakeMessage("300")
        await bot.handle_deposit_amount(deposit, state)
        assert settings["deposit"] == 300.0
        assert state.value is None

        plan = FakeMessage("/plan BTC_USDT")
        await bot.cmd_plan(plan)
        assert any("EXECUTABLE SIGNAL" in message.text for message in plan.replies)
        assert manager.status("4242")["trial_left"] == 4
        assert granted_signals == [(4242, 77)]

        for _ in range(4):
            assert manager.consume_signal("4242")[0] is True
        assert manager.check_access("4242") == (False, "paywall")

        paid = FakeMessage("/paid " + "a" * 64)
        await bot.cmd_paid(paid)
        assert manager.status("4242")["has_paid_access"] is False
        assert any("invoice" in message.text.lower() for message in paid.replies)

        status = FakeMessage("/status")
        await bot.cmd_status(status)
        assert status.replies

    asyncio.run(journey())


def test_language_choice_asks_for_the_deposit_when_none_is_saved(monkeypatch):
    monkeypatch.setattr(bot, "MINI_APP_URL", "https://panel.example/app")
    monkeypatch.setattr(bot.notifier, "active_users", set())

    async def _menu_button(*_args, **_kwargs):
        return True

    monkeypatch.setattr(bot.bot_instance, "set_chat_menu_button", _menu_button)
    monkeypatch.setattr(bot.bot_instance, "set_my_commands", _menu_button)
    monkeypatch.setattr(bot.st, "set_user_lang", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(bot.st, "get_user_settings", lambda _user_id: {"deposit": None})

    class CallbackMessage:
        def __init__(self, fail_edit=False):
            self.kwargs = {}
            self.replies = []
            self.fail_edit = fail_edit

        async def edit_text(self, text, **kwargs):
            if self.fail_edit:
                raise RuntimeError("edit failed")
            self.text = text
            self.kwargs = kwargs

        async def reply(self, text, **kwargs):
            self.text = text
            self.kwargs = kwargs
            self.replies.append(text)

    class Callback:
        def __init__(self, message):
            self.data = "lang_ru"
            self.from_user = SimpleNamespace(id=7)
            self.message = message
            self.answered = False

        async def answer(self):
            self.answered = True

    async def run():
        state = FakeState()
        callback = Callback(CallbackMessage())
        await bot.handle_lang_callback(callback, state)
        assert state.value == bot.DepositSetup.waiting_for_amount
        assert "7" in bot.notifier.active_users
        assert "5000" in callback.message.text
        assert "Language set" not in callback.message.text
        assert "Язык установлен" not in callback.message.text
        assert _button_callbacks(callback.message.kwargs["reply_markup"]) == []
        assert callback.answered

        stalled = FakeState()
        failed = Callback(CallbackMessage(fail_edit=True))
        await bot.handle_lang_callback(failed, stalled)
        assert stalled.value == bot.DepositSetup.waiting_for_amount
        assert failed.message.replies
        assert "5000" in failed.message.text

    asyncio.run(run())


def _button_callbacks(markup):
    return [
        button.callback_data
        for row in markup.inline_keyboard
        for button in row
    ]


def test_help_offers_the_main_next_actions():
    async def run():
        message = FakeMessage("/help")
        await bot.cmd_help(message)
        callbacks = _button_callbacks(message.replies[0].kwargs["reply_markup"])
        assert "request_plan" in callbacks
        assert "run_scan" in callbacks

    asyncio.run(run())


def test_scanner_word_runs_the_plan_scan_not_spikes(monkeypatch):
    called = {}

    async def scan(message):
        called["scan"] = message.text

    async def spikes(_message):
        called["spikes"] = True

    monkeypatch.setattr(bot, "cmd_scan", scan)
    monkeypatch.setattr(bot, "_handle_spikes", spikes)

    async def run():
        await bot.handle_text(FakeMessage("сканер"))

    asyncio.run(run())
    assert called.get("scan") == "/scan"
    assert "spikes" not in called


def test_free_text_routing_stays_inside_deposit_dialog(monkeypatch):
    scanned = []

    async def scan(message):
        scanned.append(message.text)

    monkeypatch.setattr(bot, "cmd_scan", scan)

    async def run():
        for text in ("сканер", "сетап BTC"):
            message = FakeMessage(text)
            message.chat.type = "private"
            await bot.router.propagate_event(
                "message", message,
                raw_state=bot.DepositSetup.waiting_for_amount.state,
                state=FakeState(),
                bot=bot.bot_instance,
            )
            assert len(message.replies) == 1
            assert "5000" in message.replies[0].text

        idle_message = FakeMessage("сканер")
        idle_message.chat.type = "private"
        await bot.router.propagate_event(
            "message", idle_message,
            raw_state=None,
            state=FakeState(),
            bot=bot.bot_instance,
        )

    asyncio.run(run())
    assert scanned == ["/scan"]


def test_onboarding_deposit_handler_runs_through_router_in_fsm(monkeypatch):
    saved = []
    monkeypatch.setattr(bot.st, "set_user_setting", lambda user_id, key, value: saved.append((user_id, key, value)))
    monkeypatch.setattr(bot.st, "get_user_settings", lambda _user_id: {"risk_pct": 1.0})
    monkeypatch.setattr(bot.access_manager, "ensure_user", lambda _user_id: None)

    async def run():
        message = FakeMessage("300")
        message.chat.type = "private"
        state = FakeState()
        await bot.router.propagate_event(
            "message", message,
            raw_state=bot.DepositSetup.waiting_for_amount.state,
            state=state,
            bot=bot.bot_instance,
        )
        return message, state

    message, state = asyncio.run(run())
    assert saved == [(4242, "deposit", 300.0)]
    assert state.value is None
    assert len(message.replies) == 1
    assert "300" in message.replies[0].text


def test_free_text_handler_is_only_registered_for_idle_state():
    handler = next(
        item for item in bot.free_text_router.message.handlers
        if item.callback is bot.handle_text
    )
    assert handler.callback.__module__ == "core.free_text_handlers"
    assert any(
        isinstance(item.callback, StateFilter) and item.callback.states == (None,)
        for item in handler.filters
    )


def test_route_domains_preserve_order_and_private_chat_gate(monkeypatch):
    assert [child.name for child in bot.router.sub_routers] == [
        "onboarding", "access", "trading", "free_text",
    ]
    called = []

    async def scan(_message):
        called.append("scan")

    async def answer(_message, text):
        called.append(("private_only", text))

    async def callback_answer(_callback, text, **_kwargs):
        called.append(("private_callback_only", text))

    monkeypatch.setattr(bot, "cmd_scan", scan)
    monkeypatch.setattr(bot.types.Message, "answer", answer)
    monkeypatch.setattr(bot.types.CallbackQuery, "answer", callback_answer)

    async def run():
        message = bot.types.Message(
            message_id=1,
            date=datetime.now(timezone.utc),
            chat=bot.types.Chat(id=-100, type="group"),
            from_user=bot.types.User(id=4242, is_bot=False, first_name="Tester"),
            text="сканер",
        )
        await bot.router.propagate_event(
            "message", message, raw_state=None, state=FakeState(),
            bot=bot.bot_instance,
        )
        callback = bot.types.CallbackQuery(
            id="group-callback",
            from_user=message.from_user,
            chat_instance="group-chat",
            message=message,
            data="set_deposit",
        )
        await bot.router.propagate_event(
            "callback_query", callback, raw_state=None, state=FakeState(),
            bot=bot.bot_instance,
        )

    asyncio.run(run())
    assert [kind for kind, _ in called] == [
        "private_only", "private_callback_only",
    ]


def test_extracted_access_routes_reject_non_admin_through_dispatcher(monkeypatch):
    monkeypatch.setattr(bot, "is_admin", lambda _user_id: False)
    monkeypatch.setattr(
        bot.access_manager, "grant_access",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("grant called")),
    )
    monkeypatch.setattr(
        bot.access_manager, "revoke_access",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("revoke called")),
    )
    replies = []

    async def reply(_message, text, **_kwargs):
        replies.append(text)

    monkeypatch.setattr(bot.types.Message, "reply", reply)

    async def run():
        for text in ("/grant 42", "/revoke 42", "/approve_referral 42"):
            message = bot.types.Message(
                message_id=len(text), date=datetime.now(timezone.utc),
                chat=bot.types.Chat(id=4242, type="private"),
                from_user=bot.types.User(id=4242, is_bot=False, first_name="Tester"),
                text=text,
            )
            await bot.router.propagate_event(
                "message", message, raw_state=None,
                state=FakeState(), bot=bot.bot_instance,
            )

    asyncio.run(run())
    assert replies == ["⛔️ Admin only."] * 3


def test_extracted_trading_routes_keep_deposit_gate_through_dispatcher(monkeypatch):
    gated = []

    async def require_deposit(message):
        gated.append(message.text)
        return False

    monkeypatch.setattr(bot, "require_deposit", require_deposit)

    async def run():
        for text in ("/setup BTC_USDT", "/spikes", "/plan BTC_USDT", "/scan", "/digest"):
            message = bot.types.Message(
                message_id=len(text), date=datetime.now(timezone.utc),
                chat=bot.types.Chat(id=4242, type="private"),
                from_user=bot.types.User(id=4242, is_bot=False, first_name="Tester"),
                text=text,
            )
            await bot.router.propagate_event(
                "message", message, raw_state=None,
                state=FakeState(), bot=bot.bot_instance,
            )

    asyncio.run(run())
    assert gated == [
        "/setup BTC_USDT", "/spikes", "/plan BTC_USDT", "/scan", "/digest",
    ]


def test_free_text_uses_the_ticker_not_the_request_word(monkeypatch):
    setup_symbols = []
    analyzed_symbols = []

    async def setup(_message, symbol):
        setup_symbols.append(symbol)

    async def access(_message):
        return "paid"

    async def validate(message):
        analyzed_symbols.append(message.text.split()[-1])
        return None

    monkeypatch.setattr(bot, "_handle_setup", setup)
    monkeypatch.setattr(bot, "gate_access", access)
    monkeypatch.setattr(bot, "cmd_plan", validate)

    async def run():
        await bot.handle_text(FakeMessage("сигнал по ASTER"))
        await bot.handle_text(FakeMessage("анализ BTC"))
        missing = FakeMessage("сигнал по")
        await bot.handle_text(missing)
        assert missing.replies and "ETH" in missing.replies[0].text

    asyncio.run(run())
    assert setup_symbols == ["ASTER"]
    assert analyzed_symbols == ["BTC"]


def test_trade_state_is_refreshed_before_lifecycle_messages(monkeypatch):
    calls = []

    def load_signals():
        return [{"id": 77, "symbol": "BTC_USDT", "status": "active"}]

    def prices():
        calls.append("prices")
        return {"BTC_USDT": 100.0}

    def advance(_signal_id, _price, *, checked_at, candles):
        assert checked_at and candles == []
        calls.append("advance")
        return {"events": []}

    async def deliver(_loop):
        calls.append("deliver")
        return 0, 0

    def finish_cycle(*_args, **_kwargs):
        raise asyncio.CancelledError()

    monkeypatch.setattr(bot.st, "load_trackable_signals", load_signals)
    monkeypatch.setattr(bot, "_public_signal_prices", prices)
    monkeypatch.setattr(bot.st, "update_signal_lifecycle", advance)
    monkeypatch.setattr(bot, "_deliver_pending_signal_updates", deliver)
    monkeypatch.setattr(bot.st, "record_runtime_health", finish_cycle)

    asyncio.run(bot.signal_lifecycle_loop())
    assert calls == ["prices", "advance", "deliver"]


def test_exit_audit_still_checks_wicks_on_ticker_failure(monkeypatch):
    calls = []
    start = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=1)
    active = dict(id=77, symbol="BTC_USDT", status="active", entry_hit_at=start)
    pending = dict(id=78, symbol="BTC_USDT", status="replay_pending")

    def no_prices():
        raise TimeoutError

    def candles(symbol, interval, limit, **bounds):
        assert symbol == "BTC_USDT" and interval == "1m"
        assert bounds["start"] == int(start.timestamp())
        calls.append("candles")
        return [{"time": bounds["start"], "high": 103, "low": 91, "close": 101}]

    def advance(sid, price, *, checked_at, candles):
        assert sid == 77 and price is None and candles[0]["low"] == 91
        calls.append("advance")
        return {"events": ["stop_reached"], "checked_minutes": 1}

    async def deliver(_loop):
        calls.append("deliver")
        return 0, 0

    def finish_cycle(component, *, success, details, **kwargs):
        calls.append((component, success, details.get("checked_exit_minutes")))
        raise asyncio.CancelledError()

    monkeypatch.setattr(bot.st, "load_trackable_signals", lambda: [pending, active])
    monkeypatch.setattr(bot, "_public_signal_prices", no_prices)
    monkeypatch.setattr(bot, "_public_signal_candles", candles)
    monkeypatch.setattr(bot.st, "update_signal_lifecycle", advance)
    monkeypatch.setattr(bot, "_deliver_pending_signal_updates", deliver)
    monkeypatch.setattr(bot.st, "record_runtime_health", finish_cycle)
    asyncio.run(bot.signal_lifecycle_loop())
    assert calls == ["candles", "advance", "deliver", ("signal_lifecycle", False, 1)]


def test_removed_market_scanner_is_not_started():
    assert not hasattr(bot, 'market_scanner_loop')
    assert bot.account_tracker_loop.__module__ == 'core.background_loops'


def test_extracted_plan_scanner_revisits_markets_without_an_hour_gate(monkeypatch):
    from core import background_loops

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 2, 15, 5, tzinfo=tz)

    calls = []
    scans = []

    def record(name, **kwargs):
        calls.append((name, kwargs))
        if len([item for item in calls if isinstance(item, tuple)]) == 2:
            raise asyncio.CancelledError()

    async def no_wait(_seconds):
        return None

    monkeypatch.setattr(background_loops, "datetime", FixedDatetime)
    monkeypatch.setattr(background_loops.asyncio, "sleep", no_wait)
    monkeypatch.setattr(bot, "refresh_recipients", lambda: calls.append("recipients"))
    monkeypatch.setattr(bot.st, "scanner_budget_counts", lambda *_args, **_kwargs: (0, 0))
    monkeypatch.setattr(bot.snap, "top_symbols_by_market_cap", lambda _limit: pytest.fail("No cap ranking"))
    monkeypatch.setattr(bot.sc, "scan_all", lambda symbols, **_kwargs: scans.append(symbols) or [])
    monkeypatch.setattr(bot.st, "record_runtime_health", record)

    asyncio.run(bot.plan_scanner_loop())
    assert scans == [list(SIGNAL_SYMBOLS), list(SIGNAL_SYMBOLS)]
    assert calls[0] == "recipients"
    assert calls[1][0] == "plan_scanner"
    assert calls[1][1]["success"] is False  # A requested coin returned no result.
    assert calls[1][1]["details"]["failed"] == 5
    assert calls[1][1]["details"]["requested"] == 5
    assert calls[1][1]["details"]["alerts_sent"] == 0
    assert calls[1][1]["details"]["continuous_batch"] is True


def test_continuous_scanner_rotates_whole_universe_in_bounded_batches(monkeypatch):
    from core import background_loops

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 2, 15, 5, tzinfo=tz)

    symbols = [f"FUTURE{i}_USDT" for i in range(17)]
    batches = []
    completed = []

    async def no_wait(_seconds):
        return None

    def record(_name, **_kwargs):
        completed.append(True)
        if len(completed) == 3:
            raise asyncio.CancelledError()

    monkeypatch.setattr(background_loops, "datetime", FixedDatetime)
    monkeypatch.setattr(background_loops.asyncio, "sleep", no_wait)
    monkeypatch.setattr(bot, "refresh_recipients", lambda: None)
    monkeypatch.setattr(bot.st, "scanner_budget_counts", lambda *_args, **_kwargs: (0, 0))
    monkeypatch.setattr(background_loops, "SIGNAL_SYMBOLS", tuple(symbols))
    monkeypatch.setattr(bot.sc, "scan_all", lambda rows, **_kwargs: batches.append(rows) or [])
    monkeypatch.setattr(bot.st, "record_runtime_health", record)

    asyncio.run(bot.plan_scanner_loop())
    assert [len(batch) for batch in batches] == [8, 8, 1]
    assert [symbol for batch in batches for symbol in batch] == symbols


@pytest.mark.parametrize("signal_id", [77, None])
def test_extracted_plan_scanner_only_delivers_persisted_signal(monkeypatch, signal_id):
    from core import background_loops

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 2, 16, 5, tzinfo=tz)

    calls = []
    plan = _actionable_plan()

    async def send(chat_id, text, **_kwargs):
        calls.append(("send", chat_id, text))
        return True

    def record(name, **kwargs):
        calls.append((name, kwargs))
        raise asyncio.CancelledError()

    monkeypatch.setattr(background_loops, "datetime", FixedDatetime)
    monkeypatch.setattr(bot, "refresh_recipients", lambda: None)
    monkeypatch.setattr(bot.st, "scanner_budget_counts", lambda *_args, **_kwargs: (0, 0))
    monkeypatch.setattr(bot.sc, "scan_all", lambda *_args, **_kwargs: [plan])
    monkeypatch.setattr(bot, "_rank_actionable_plans", lambda plans: plans)
    monkeypatch.setattr(bot, "_conf", lambda _plan: 0.8)
    monkeypatch.setattr(bot.st, "should_send_alert", lambda *_args: True)
    monkeypatch.setattr(bot.st, "save_signal", lambda *_args, **_kwargs: signal_id)
    monkeypatch.setattr(bot.st, "get_user_settings", lambda _user_id: {"deposit": 300})
    monkeypatch.setattr(bot.st, "grant_signal_access", lambda user_id, signal_id: calls.append(("grant", user_id, signal_id)))
    monkeypatch.setattr(bot.st, "should_persist_sent_marker", lambda delivered: delivered > 0)
    monkeypatch.setattr(bot.st, "mark_sent", lambda *_args: calls.append(("marked",)))
    monkeypatch.setattr(bot.st, "record_runtime_health", record)
    monkeypatch.setattr(bot.notifier, "active_users", {"4242"})
    monkeypatch.setattr(bot.notifier, "send_message_to_user", send)
    monkeypatch.setattr(bot, "render_auto_alert", lambda *_args, **_kwargs: "ALERT")
    monkeypatch.setattr(bot, "_with_signal_identity", lambda text, *_args: text)
    monkeypatch.setattr(bot, "_alert_keyboard", lambda *_args: None)
    monkeypatch.setattr(bot, "get_lang", lambda _user_id: "ru")

    asyncio.run(bot.plan_scanner_loop())
    assert (("send", "4242", "ALERT") in calls) is (signal_id is not None)
    assert (("grant", 4242, 77) in calls) is (signal_id is not None)
    assert (("marked",) in calls) is (signal_id is not None)
    assert next(item[1]["details"]["alerts_sent"] for item in calls if item[0] == "plan_scanner") == int(signal_id is not None)


@pytest.mark.parametrize("connected_balance,deposit,note", [
    (0, 0, "Фьючерсный баланс BingX равен нулю"),
    (None, 0, "Расчётный депозит равен нулю или не указан"),
])
def test_scanner_delivers_unpriced_signal_with_zero_balance(monkeypatch, connected_balance, deposit, note):
    from core import background_loops

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 2, 16, 5, tzinfo=tz)

    sent = []
    async def send(chat_id, text, **_kwargs):
        sent.append((chat_id, text))
        return True

    def record(_name, **_kwargs):
        raise asyncio.CancelledError()

    monkeypatch.setattr(background_loops, "datetime", FixedDatetime)
    monkeypatch.setattr(bot, "refresh_recipients", lambda: None)
    monkeypatch.setattr(bot.st, "scanner_budget_counts", lambda *_args, **_kwargs: (0, 0))
    monkeypatch.setattr(bot.sc, "scan_all", lambda *_args, **_kwargs: [_actionable_plan()])
    monkeypatch.setattr(bot, "_rank_actionable_plans", lambda plans: plans)
    monkeypatch.setattr(bot, "_conf", lambda _plan: 0.8)
    monkeypatch.setattr(bot.st, "should_send_alert", lambda *_args: True)
    monkeypatch.setattr(bot.st, "save_signal", lambda *_args, **_kwargs: 77)
    monkeypatch.setattr(bot.st, "refresh_user_balance", lambda _uid: connected_balance)
    monkeypatch.setattr(bot.st, "get_user_settings", lambda _uid: {"deposit": deposit})
    monkeypatch.setattr(bot.st, "user_accepts_symbol", lambda *_args: True)
    monkeypatch.setattr(bot.st, "grant_signal_access", lambda *_args: None)
    monkeypatch.setattr(bot.st, "should_persist_sent_marker", lambda count: count > 0)
    monkeypatch.setattr(bot.st, "mark_sent", lambda *_args: None)
    monkeypatch.setattr(bot.st, "record_runtime_health", record)
    monkeypatch.setattr(bot.notifier, "active_users", {"4242"})
    monkeypatch.setattr(bot.notifier, "send_message_to_user", send)
    monkeypatch.setattr(bot, "render_auto_alert", lambda *_args, **_kwargs: pytest.fail("Zero balance was priced"))
    monkeypatch.setattr(bot, "_with_signal_identity", lambda text, *_args: text)
    monkeypatch.setattr(bot, "_alert_keyboard", lambda *_args: None)
    monkeypatch.setattr(bot, "get_lang", lambda _uid: "ru")

    asyncio.run(bot.plan_scanner_loop())
    assert len(sent) == 1 and sent[0][0] == "4242"
    assert note in sent[0][1]
    assert "Entry: <code>100</code>" in sent[0][1]
    assert "TP2: <code>110</code>" in sent[0][1]
    assert "1000" not in sent[0][1]


def test_bare_symbol_offers_one_plan_and_a_greeting_asks_for_language(monkeypatch):
    async def fail_plan(_message):
        raise AssertionError("plan must wait for the button")

    monkeypatch.setattr(bot, "cmd_plan", fail_plan)
    monkeypatch.setattr(bot.st, "language_is_chosen", lambda _user_id: False)

    async def run():
        symbol = FakeMessage("btc")
        await bot.handle_text(symbol)
        callbacks = _button_callbacks(symbol.replies[0].kwargs["reply_markup"])
        assert callbacks == ["plan_for:BTC"]

        greeting = FakeMessage("hello")
        await bot.handle_text(greeting)
        callbacks = _button_callbacks(greeting.replies[0].kwargs["reply_markup"])
        assert "lang_en" in callbacks
        assert "lang_ru" in callbacks
        assert "set_deposit" not in callbacks
        assert all(callback is None or str(callback).startswith("lang_") for callback in callbacks)

    asyncio.run(run())


def test_first_minute_ends_with_open_and_a_btc_plan(monkeypatch):
    monkeypatch.setattr(bot, "MINI_APP_URL", "https://panel.example/app")
    chosen = {"value": False}
    settings = {"deposit": None, "risk_pct": 1.0}

    async def _menu(*_args, **_kwargs):
        return True

    monkeypatch.setattr(bot.bot_instance, "set_chat_menu_button", _menu)
    monkeypatch.setattr(bot.bot_instance, "set_my_commands", _menu)
    monkeypatch.setattr(bot.st, "language_is_chosen", lambda _user_id: chosen["value"])
    monkeypatch.setattr(bot.st, "set_user_lang", lambda *_args, **_kwargs: chosen.update(value=True))
    monkeypatch.setattr(bot.st, "get_user_settings", lambda _user_id: dict(settings))
    monkeypatch.setattr(bot.st, "set_user_setting", lambda _user_id, key, value: settings.update({key: value}))

    async def run():
        start = FakeMessage("/start")
        await bot.cmd_start(start, FakeState())
        assert _button_callbacks(start.replies[0].kwargs["reply_markup"]) == [
            "lang_ru", "lang_en", "lang_de", "lang_fr", "lang_es",
        ]

        callback = type("Callback", (), {})()
        callback.data = "lang_en"
        callback.from_user = SimpleNamespace(id=7)
        callback.message = type("Msg", (), {"kwargs": {}})()

        async def edit_text(text, **kwargs):
            callback.message.text = text
            callback.message.kwargs = kwargs

        async def answer():
            return None

        callback.message.edit_text = edit_text
        callback.answer = answer
        state = FakeState()
        await bot.handle_lang_callback(callback, state)
        assert state.value == bot.DepositSetup.waiting_for_amount
        assert "5000" in callback.message.text
        assert _button_callbacks(callback.message.kwargs["reply_markup"]) == []

        deposit = FakeMessage("5000")
        await bot.handle_deposit_amount(deposit, FakeState())
        buttons = [button for row in deposit.replies[0].kwargs["reply_markup"].inline_keyboard for button in row]
        assert any(getattr(button, "web_app", None) for button in buttons)
        assert any(button.callback_data == "plan_for:BTC" for button in buttons)
        assert not any(str(button.callback_data or "").startswith("lang_") for button in buttons)

    asyncio.run(run())


def test_skip_open_button_does_not_open_a_trade_plan(monkeypatch):
    monkeypatch.setattr(bot, "MINI_APP_URL", "https://panel.example/app?signal_id=9")
    markup = bot._no_setup_keyboard("ru", "BTC_USDT")
    buttons = [button for row in markup.inline_keyboard for button in row]
    assert len(buttons) == 1
    button = buttons[0]
    assert button.text == "Открыть"
    url = button.web_app.url
    assert "no_setup=BTC_USDT" in url
    assert "signal_id" not in url
    monkeypatch.setattr(bot, "MINI_APP_URL", "")
    fallback = bot._no_setup_keyboard("ru", "ETH_USDT")
    only = [button for row in fallback.inline_keyboard for button in row]
    assert len(only) == 1
    assert only[0].callback_data == "another_symbol"
    assert not getattr(only[0], "web_app", None)


def test_set_replies_saved_and_opens_the_panel(monkeypatch):
    monkeypatch.setattr(bot, "MINI_APP_URL", "https://panel.example/app")
    monkeypatch.setattr(bot.st, "set_user_setting", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(bot, "_has_saved_deposit", lambda _user_id: True)

    async def run():
        saved = FakeMessage("/set risk=1")
        await bot.cmd_set(saved)
        assert "lev=" not in saved.replies[0].text
        assert "margin=" not in saved.replies[0].text
        button = saved.replies[0].kwargs["reply_markup"].inline_keyboard[0][0]
        assert "view=settings" in str(button.web_app.url)

        usage = FakeMessage("/set")
        await bot.cmd_set(usage)
        assert "lev=" not in usage.replies[0].text
        assert "margin=" not in usage.replies[0].text

    asyncio.run(run())

    monkeypatch.setattr(miniapp, "DATABASE_URL", "")
    monkeypatch.setattr(miniapp, "BOT_TOKEN", "")
    monkeypatch.setattr(miniapp, "DEMO_MODE", True)
    with TestClient(miniapp.app) as client:
        assert client.get("/api/me").status_code == 200
        signals = client.get("/api/signals")
        assert signals.status_code == 200
        assert signals.json()[0]["sizing"]["tradable"] is True


@pytest.mark.parametrize("unavailable", [False, True])
def test_account_command_refreshes_balance_and_distinguishes_zero_from_failure(monkeypatch, unavailable):
    from miniapp.bingx_account import AccountUnavailable
    settings = {"deposit": 1500, "risk_pct": 1, "lev": 10, "margin": "cross"}
    refreshed = []
    def refresh(uid):
        refreshed.append(uid)
        if unavailable:
            raise AccountUnavailable("unavailable")
        settings["deposit"] = 0
        return 0
    monkeypatch.setattr(bot.st, "refresh_user_balance", refresh)
    monkeypatch.setattr(bot.st, "get_user_settings", lambda _uid: dict(settings))
    monkeypatch.setattr(bot, "get_lang", lambda _uid: "ru")
    monkeypatch.setattr(bot, "_access_status_text", lambda *_: "")
    monkeypatch.setattr(bot, "_settings_keyboard", lambda *_: None)
    message = FakeMessage("/account")
    asyncio.run(bot.cmd_settings(message))
    text = message.replies[0].text
    assert refreshed == [4242]
    assert "Аккаунт" in text
    if unavailable:
        assert "недоступен" in text
        assert "1,500" not in text
    else:
        assert "0.00 USDT" in text
        assert "не установлен" not in text
