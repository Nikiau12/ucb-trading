"""Private Telegram delivery, with a fake transport and disposable PostgreSQL."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Chat, Message, User
import psycopg

from core import background_loops
from core.notifier import Notifier
from miniapp import app
from test_group_database import database
from test_personal_scan_database import idea, prefs
from trading import state


def test_forbidden_is_private_persistent_and_reversible(database, monkeypatch, caplog):
    from test_user_journey_e2e import bot
    url, _ = database
    uid = 90452
    calls = []
    access = SimpleNamespace(check_access=lambda _: (True, "trial"), consume_signal=calls.append)
    forbidden = TelegramForbiddenError(method=object(), message="Forbidden: bot was blocked by the user")
    transport = SimpleNamespace(send_message=AsyncMock(side_effect=[forbidden, True, True]))
    notifier = Notifier(transport, access_manager=access, save_delivery_pause=state.set_delivery_pause)
    monkeypatch.setattr(bot, "notifier", notifier)
    monkeypatch.setattr(app, "DATABASE_URL", url)
    monkeypatch.setattr(app, "get_user", lambda _: {"id": uid})
    monkeypatch.setattr(app, "bot_username", lambda: "testBot")
    monkeypatch.setattr(app, "subscription_fields", lambda *_args, **_kwargs: {})

    async def exercise():
        assert not await notifier.send_message_to_user(uid, "first")
        assert calls == [] and state.load_delivery_pauses() == {str(uid)}
        assert str(uid) not in caplog.text
        assert await notifier.send_message_to_user("90453", "next chat")
        assert calls == ["90453"]
        assert app.me("signed")["telegram_delivery_paused"] is True
        restarted = Notifier(transport, access_manager=access, save_delivery_pause=state.set_delivery_pause)
        restarted.paused_users.update(state.load_delivery_pauses())
        monkeypatch.setattr(bot, "notifier", restarted)
        assert not await restarted.send_message_to_user(str(uid), "no repeat")
        assert transport.send_message.await_count == 2

        def membership(status, kind="private"):
            return SimpleNamespace(chat=Chat(id=uid, type=kind), new_chat_member=SimpleNamespace(
                user=SimpleNamespace(id=bot.bot_instance.id), status=status))

        await bot.private_bot_membership(membership("member", "group"))
        assert state.load_delivery_pauses() == {str(uid)}
        await bot.private_bot_membership(membership("member"))
        assert state.load_delivery_pauses() == set()
        await bot.private_bot_membership(membership("kicked"))
        assert state.load_delivery_pauses() == {str(uid)}
        message = Message(message_id=1, date=datetime.now(timezone.utc), chat=Chat(id=uid, type="private"),
                          from_user=User(id=uid, is_bot=False, first_name="Tester"), text="/start resume")
        handle = AsyncMock()
        await bot.PrivateChatMiddleware()(handle, message, {})
        handle.assert_awaited_once()
        assert not state.load_delivery_pauses() and not restarted.paused_users
        assert app.me("signed")["telegram_delivery_paused"] is False
        assert await restarted.send_message_to_user(uid, "fresh")
        assert calls == ["90453", str(uid)]

    asyncio.run(exercise())


def test_transport_error_does_not_pause_chat():
    transport = SimpleNamespace(send_message=AsyncMock(side_effect=[TimeoutError(), True]))
    notifier = Notifier(transport)
    assert not asyncio.run(notifier.send_message_to_user("321", "one"))
    assert not notifier.paused_users
    assert asyncio.run(notifier.send_message_to_user("321", "two"))


def test_mixed_sol_scan_isolates_blocked_chat_and_personal_claims(database, monkeypatch):
    from test_user_journey_e2e import bot
    url, _ = database
    monkeypatch.setenv("UCB_DIRECTION_PILOT", "1")
    symbol = "SOL_USDT"
    plan = idea(symbol, "long")
    with psycopg.connect(url) as conn:
        prefs(conn, 104, long=[symbol])
        prefs(conn, 105, long=[symbol])
    sent = []

    async def send(chat_id, **_kwargs):
        sent.append(chat_id)
        if chat_id == "101":
            raise TelegramForbiddenError(method=object(), message="Forbidden")
        return True

    def check_access(uid):
        if uid == "102":
            raise RuntimeError("recipient account unavailable")
        return True, "paid"

    notifier = Notifier(SimpleNamespace(send_message=send), access_manager=SimpleNamespace(check_access=check_access),
                        save_delivery_pause=state.set_delivery_pause)
    monkeypatch.setattr(bot, "notifier", notifier)
    monkeypatch.setattr(bot.st, "DATABASE_URL", url)
    monkeypatch.setattr(bot.st, "refresh_user_balance", lambda _: 0)
    monkeypatch.setattr(bot, "get_lang", lambda _: "ru")
    monkeypatch.setattr(bot.sc, "scan_all", lambda *_args, **_kwargs: [plan])
    monkeypatch.setattr(bot.core_plan, "prepare_for_publication", lambda p, *, source: p)
    monkeypatch.setattr(bot, "_alert_keyboard", lambda *_: None)
    now = datetime.now(timezone.utc)

    async def scan(users, demand=None):
        summary, ok = await background_loops._scan_setup_batch(
            bot, asyncio.get_running_loop(), now, plan["strategy"]["signal_time"], [symbol], users, demand, 1)
        assert ok
        return summary

    async def exercise():
        await notifier.set_delivery_pause(105, "blocked")
        shared = await scan(("101", "102", "103"))
        personal = await scan(("104", "105"), {symbol: ("long",)})
        for summary in (shared, personal):
            assert summary["deliveries_sent"] == summary["alerts_sent"] == summary["recipients_paused"] == 1
        assert (await scan(("104", "105"), {symbol: ("long",)}))["alerts_sent"] == 0
        assert sent == ["101", "103", "104"]

    asyncio.run(exercise())
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT telegram_user_id, status FROM personal_scan_deliveries").fetchall() == [(104, "sent")]
        assert conn.execute("""SELECT a.telegram_user_id, s.source FROM user_signal_access a
                               JOIN signals s ON s.id = a.signal_id ORDER BY 1""").fetchall() == [
            (103, "scanner"), (104, "personal_scanner"),
        ]
