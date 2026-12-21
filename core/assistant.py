"""Opt-in private chat. Existing command routers, access logic and FSM take priority."""

import asyncio
import io
import os
import re

import psycopg
from aiogram import F
from aiogram.filters import Command, StateFilter
from aiogram.types import InlineKeyboardButton as Button
from aiogram.types import InlineKeyboardMarkup, WebAppInfo

from miniapp.advisor import dialogue, store


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=4)


def in_db(fn, *args):
    with connect() as conn:
        return fn(conn, *args)


def available():
    return bool(os.getenv("DATABASE_URL")) and store.enabled()


def keyboard(services, p=None):
    items = []
    if p:
        for row in [("Рынок", "Риск"), ("Мои сделки", "Новости")]:
            items.append(
                [
                    Button(
                        text=t,
                        callback_data="ua:q"
                        + str(["Рынок", "Риск", "Мои сделки", "Новости"].index(t)),
                    )
                    for t in row
                ]
            )
    else:
        items.append(
            [Button(text="Включить локальный режим", callback_data="ua:local")]
        )
    if services.MINI_APP_URL:
        items.append(
            [
                Button(
                    text="Личный кабинет и настройки AI",
                    web_app=WebAppInfo(url=services._panel_url("assistant")),
                )
            ]
        )
    if p:
        items.append(
            [
                Button(text="Новый диалог", callback_data="ua:clear"),
                Button(text="Удалить данные AI", callback_data="ua:delete"),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=items)


async def panel(message, services, uid):
    if not available():
        return await message.answer(
            "Ассистент временно недоступен. Команды бота работают как обычно."
        )
    p, _ = await asyncio.to_thread(in_db, store.profile, uid)
    if not p:
        text = (
            "UCB · личный ассистент\n\nВ локальном режиме UCB хранит историю диалога до 30 дней для продолжения разговора. "
            "Доступ к счёту, внешняя модель, голос и уведомления включаются отдельно в кабинете. "
            "Не присылай ключи или пароли. Управление данными и отключение — /ai."
        )
    else:
        status = (
            "AI и сводки" if p.external and dialogue.models() else "Локальная аналитика"
        )
        text = (
            status
            + " · UCB\n\nНапиши вопрос. Например, «Рынок BTC», «Мои сделки за неделю» или «Сигнал #123». "
            "Продолжить можно в кабинете. /ai открывает управление данными."
        )
    await message.answer(text, reply_markup=keyboard(services, p))


async def submit(message, services, uid, text, request_id, origin="telegram"):
    try:
        await asyncio.to_thread(in_db, store.enqueue, uid, text, request_id, origin)
    except ValueError as exc:
        if str(exc) == "consent":
            await panel(message, services, uid)
        elif str(exc) == "quota":
            await message.answer("Достигнут лимит запросов. Попробуй позже.")
        else:
            await message.answer(
                "Проверь сообщение. До 2000 символов, без ключей или паролей."
            )
        return
    try:
        await services.bot_instance.send_chat_action(uid, "typing")
    except Exception:
        pass


async def chat_if_active(message, services):
    if (
        not available()
        or not message.from_user
        or message.text.startswith("/")
        or not message.text.strip()
    ):
        return False
    if (
        getattr(message, "forward_origin", None)
        or message.chat.id != message.from_user.id
    ):
        return False
    if re.fullmatch(
        r"(?i)(?:сканер|scanner|(?:анализ|сигнал|сетап|setup|signal|analysis)\s+[a-z]{2,12}|(?:BTC|ETH|SOL|DOT|SUI)(?:[-_/]?USDT)?)",
        message.text.strip(),
    ):
        return False
    uid = message.from_user.id
    p, _ = await asyncio.to_thread(in_db, store.profile, uid)
    if not p:
        return False
    await submit(message, services, uid, message.text, "tg" + str(message.message_id))
    return True


def bind(router, s):
    @router.message(Command("ai"))
    async def command(message, state):
        if message.from_user and message.chat.id == message.from_user.id:
            if await state.get_state() == s.DepositSetup.waiting_for_amount.state:
                await state.clear()
            await panel(message, s, message.from_user.id)

    @router.callback_query(F.data.startswith("ua:"))
    async def button(callback):
        m = callback.message
        uid = callback.from_user.id
        if not m or m.chat.id != uid or not available():
            await callback.answer("Недоступно")
            return
        await callback.answer()
        action = callback.data[3:]
        if action == "local":

            def start(db):
                if not store.profile(db, uid)[0]:
                    store.save(db, uid, store.Preferences(), s.get_lang(uid))

            await asyncio.to_thread(in_db, start)
        elif action == "delete":
            await m.answer(
                "Удалить профиль ассистента, журнал UCB и переписку в UCB? Биржевые ордера и подписка сохранятся.",
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[
                        [Button(text="Подтверждаю удаление", callback_data="ua:erase")]
                    ]
                ),
            )
            return
        elif action == "erase":
            await asyncio.to_thread(in_db, store.forget, uid)
            await m.answer(
                "Данные ассистента удалены. Сообщения в Telegram остаются в твоём чате."
            )
            return
        elif action == "clear":
            await asyncio.to_thread(in_db, store.clear, uid)
        elif action in {"q0", "q1", "q2", "q3"}:
            await submit(
                m,
                s,
                uid,
                ["Рынок", "Риск", "Сделки за 30 дней", "Новости"][int(action[1])],
                "cb" + callback.id,
            )
            return
        elif action.startswith("note") and action[4:].isdigit():

            def remember(db):
                p, _ = store.profile(db, uid, True)
                row = db.execute(
                    "SELECT question FROM advisor_turns WHERE uid=%s AND id=%s AND kind LIKE 'memory|%%'",
                    (uid, int(action[4:])),
                ).fetchone()
                if row and p and p.memory:
                    p.note = dialogue.propose(row[0])
                    store.save(db, uid, p)
                    return True

            ok = await asyncio.to_thread(in_db, remember)
            await m.answer(
                "Заметка сохранена. Лимиты не изменены."
                if ok
                else "Заметка устарела или память отключена."
            )
            return
        await panel(m, s, uid)

    @router.message(StateFilter(None), F.voice)
    async def voice(message):
        uid = message.from_user.id
        if (
            message.chat.id != uid
            or getattr(message, "forward_origin", None)
            or not available()
        ):
            return
        p, epoch = await asyncio.to_thread(in_db, store.profile, uid)
        if not p or not p.voice or not p.external or not dialogue.models():
            await message.answer(
                "Голос требует включённой расшифровки OpenAI. Сейчас можно отправить текст. Настройки — /ai."
            )
            return
        v = message.voice
        if v.duration > 180 or not v.file_size or v.file_size > 10000000:
            await message.answer("Отправь голосовое до 3 минут и 10 МБ.")
            return
        if not await asyncio.to_thread(
            in_db, store.meter, uid, "audio", max(1, v.duration), 600
        ):
            await message.answer("Дневной лимит аудио исчерпан.")
            return
        try:
            with io.BytesIO() as buf:
                await s.bot_instance.download(v, destination=buf, timeout=20)

                def allowed(db):
                    current, ver = store.profile(db, uid, True)
                    return (
                        current
                        and current.voice
                        and ver == epoch
                        and store.meter(
                            db,
                            0,
                            "audio",
                            max(1, v.duration),
                            int(os.environ.get("UCB_DAILY_VOICE_SECONDS", "3600")),
                        )
                    )

                if not await asyncio.to_thread(in_db, allowed):
                    await message.answer(
                        "Расшифровка сейчас недоступна. Отправь вопрос текстом."
                    )
                    return
                text = await asyncio.to_thread(dialogue.transcribe, buf.getvalue())
            current, version = await asyncio.to_thread(in_db, store.profile, uid)
            if current and current.voice and version == epoch:
                await submit(
                    message, s, uid, text, "tg" + str(message.message_id), "voice"
                )
        except Exception:
            await message.answer(
                "Не удалось распознать голос. Можно повторить вопрос текстом."
            )
