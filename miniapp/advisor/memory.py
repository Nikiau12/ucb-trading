"""Opt-in trader memory. User statements and measured behavior have separate sources."""

import logging
import re
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from .market import DAY

log = logging.getLogger("ucb.memory")
LIMIT = 20
LABELS = {"goal": "Цель", "habit": "Привычка", "mistake": "Ошибка", "note": "Заметка"}
PATTERNS = {
    "over": "Риск выше личного лимита при первой проверке",
    "stop": "Полное покрытие стопом не подтверждено при первой проверке",
    "repeat": "Повторный вход по монете в течение 12 часов после убытка",
    "counter": "Вход против дневного тренда",
    "short_hold": "Позиция удерживалась меньше часа",
    "long_hold": "Позиция удерживалась не меньше суток",
}


def enabled(p):
    return bool(p and p.memory and p.long_memory)


def intent(q):
    """Only explicit instructions and unambiguous first-person trading statements."""
    text = " ".join(q.split())
    if re.match(
        r"^(?:не запоминай|не надо запоминать|забудь|удали из памяти)\b", text, re.I
    ):
        return "manage"
    if re.match(r"^(?:запомни|запиши в память|remember)\b", text, re.I):
        return "remember"
    if (
        re.search(
            r"\b(?:привычк\w*|повторяющиеся ошибки|ошибки (?:я )?повторя\w*|мои частые ошибки|памят[ьи])\b",
            text,
            re.I,
        )
        and re.search(
            r"\b(?:какие|что|мои|покажи|напомни|перечисли|вспомни|помнишь)\b",
            text,
            re.I,
        )
        and not re.search(
            r"\b(?:разбери|проанализируй|с учетом|учитывая|сделки за)\b",
            text.lower().replace("ё", "е"),
        )
    ):
        return "recall"
    if "?" in text:
        return None
    if re.match(
        r"^моя (?:новая )?(?:цель|торговая привычка|привычка|ошибка)\s*[:—–-]\s*\S",
        text,
        re.I,
    ):
        return "remember"
    if re.match(r"^я (?:часто|обычно|регулярно) ", text, re.I) and re.search(
        r"\b(?:торгую|переторговываю|усредняю|вхожу на откате|стоп\w*|тейк\w*|позици\w*|"
        r"сделк\w*|л[оа]нг\w*|шорт\w*|риск\w*|плеч[оа]|убыт\w*|прибыл\w*|btc|eth|sol)\b",
        text,
        re.I,
    ):
        return "remember"
    return None


def _boundary(db, uid, through=None):
    # Keep the visible conversation. Older messages must not reintroduce removed facts.
    db.execute(
        """UPDATE advisor_profiles SET epoch=nextval('advisor_epoch'),
        context_after=GREATEST(context_after,COALESCE(%s::bigint,
            (SELECT max(id) FROM advisor_turns WHERE uid=%s),0))
        WHERE uid=%s""",
        (through, uid, uid),
    )


def erase(db, uid, item=None):
    """Caller serializes edits on the owner's profile."""
    if item is not None:
        if not db.execute(
            "DELETE FROM advisor_memories WHERE uid=%s AND id=%s RETURNING id",
            (uid, item),
        ).fetchone():
            return False
    else:
        db.execute("DELETE FROM advisor_memories WHERE uid=%s", (uid,))
        db.execute("DELETE FROM advisor_memory_days WHERE uid=%s", (uid,))
        db.execute(
            "UPDATE advisor_profiles SET learn_after=floor(extract(epoch FROM now()))+1 WHERE uid=%s",
            (uid,),
        )
    _boundary(db, uid)
    return True


def unsafe(text):
    from . import store

    return store.sensitive(text) or re.search(
        r"https?://|@|(?:парол|код доступа|\bключ(?:и|а|ей)?\b|секрет|seed|токен доступа|api[ -]?key|passwor|private key|secret|сид[- ]?фраз)|\d{9,}",
        text,
        re.I,
    )


def remember(db, uid, q, turn_id=None):
    """Called once in the same transaction as the completion, under the profile lock."""
    body = re.sub(
        r"^(?:запомни|запиши в память|remember)\b[ ,:—-]*(?:что\s+)?",
        "",
        " ".join(q.split()),
        flags=re.I,
    ).strip()
    if not body or len(body) > 300 or "?" in body:
        return "Не сохранил. Напиши одно утверждение до 300 символов после «Запомни»."
    if unsafe(body):
        return "Не сохранил. Не добавляй в память ключи, пароли, ссылки или контакты."
    if re.search(r"\b(?:цель|цели|хочу|стремлюсь|планирую)\b", body, re.I):
        kind = "goal"
    elif re.search(r"\b(?:ошиб\w*|нарушаю|срываюсь|слишком|забываю)\b", body, re.I):
        kind = "mistake"
    elif re.search(
        r"\b(?:привычк\w*|часто|обычно|регулярно|всегда|предпочитаю|торгую)\b",
        body,
        re.I,
    ):
        kind = "habit"
    else:
        kind = "note"
    rows = db.execute(
        "SELECT body FROM advisor_memories WHERE uid=%s", (uid,)
    ).fetchall()
    if any(row[0].casefold() == body.casefold() for row in rows):
        return "Такая запись уже есть в долгосрочной памяти."
    if kind == "goal" and re.match(r"^(?:моя )?новая цель\b", body, re.I):
        db.execute("DELETE FROM advisor_memories WHERE uid=%s AND kind='goal'", (uid,))
        _boundary(db, uid, turn_id)
    if (
        db.execute(
            "SELECT count(*) FROM advisor_memories WHERE uid=%s", (uid,)
        ).fetchone()[0]
        >= LIMIT
    ):
        return "В памяти уже 20 записей. Освободи место в настройках UCB AI."
    db.execute(
        "INSERT INTO advisor_memories(uid,kind,body) VALUES(%s,%s,%s)",
        (uid, kind, body),
    )
    return f"Запомнил с твоих слов. {LABELS[kind]} — «{body}».\nНастройки и лимиты не менялись."


def _daily(trades, start):
    # A previous exit must already be known at entry. Overlapping positions don't qualify.
    groups = defaultdict(Counter)
    previous = {}
    cursor = 0
    for row in sorted(trades, key=lambda t: t["opened"]):
        while cursor < len(trades) and trades[cursor]["closed"] < row["opened"]:
            prior = trades[cursor]
            previous[prior["coin"]] = prior
            cursor += 1
        if row["closed"] < start:
            continue
        coin, side = row["coin"], row["side"]
        bucket = groups[row["closed"] // DAY, coin, side]
        bucket["total"] += 1
        prev = previous.get(coin)
        duration = row["closed"] - row["opened"]
        flags = {
            "over": row.get("over") is True,
            "stop": row.get("initial") in ("unconfirmed", "partial"),
            "repeat": prev
            and prev["net"] < 0
            and row["opened"] - prev["closed"] <= 12 * 3600,
            "counter": (row.get("phase"), side) in {("U", "SHORT"), ("D", "LONG")},
            "short_hold": 0 <= duration < 3600,
            "long_hold": duration >= DAY,
        }
        for key, hit in flags.items():
            if hit:
                bucket[key] += 1
                if row["net"] < 0:
                    bucket[key + "_loss"] += 1
    return groups


def learn(db, uid):
    """Rebuild recent UTC buckets from unique closes. Never accumulate retries."""
    floor = db.execute(
        """SELECT p.learn_after FROM advisor_profiles p JOIN advisor_accounts a USING(uid)
        WHERE uid=%s AND p.prefs->>'long_memory'='true' AND p.prefs->>'memory'='true'
        AND p.prefs->>'account'='true' AND a.history_at IS NOT NULL AND NOT a.history_error""",
        (uid,),
    ).fetchone()
    if not floor:
        return
    # Keep a margin before the 93-day raw record cutoff for preceding closes.
    today = int(time.time()) // DAY
    start = max(floor[0], (today - 90) * DAY)
    trades = [
        r[0]
        for r in db.execute(
            """SELECT fields FROM advisor_records WHERE uid=%s AND category='trade'
            AND ts>=%s ORDER BY ts,ref""",
            (uid, max(floor[0], start - DAY)),
        )
    ]
    groups = _daily(trades, start)
    db.execute(
        "DELETE FROM advisor_memory_days WHERE uid=%s AND day>=%s", (uid, start // DAY)
    )
    if groups:
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO advisor_memory_days(uid,day,coin,side,counts) VALUES(%s,%s,%s,%s,%s)",
                [(uid, day, c, s, Jsonb(dict(v))) for (day, c, s), v in groups.items()],
            )


def learn_safely(db, uid):
    # Optional memory maintenance must never roll back a successful BingX update.
    try:
        with db.transaction():
            learn(db, uid)
    except Exception as exc:
        log.warning("memory refresh skipped: %s", type(exc).__name__)


def snapshot(db, uid, p, symbols=None, side=None):
    if not enabled(p):
        return {"items": [], "patterns": []}
    items = [
        dict(id=i, kind=k, label=LABELS[k], body=text)
        for i, k, text in db.execute(
            "SELECT id,kind,body FROM advisor_memories WHERE uid=%s ORDER BY id DESC LIMIT %s",
            (uid, LIMIT),
        )
    ]
    result = dict(items=items, patterns=[])
    if not p.account:
        return result
    counts, dates = Counter(), defaultdict(set)
    for day, c, s, values in db.execute(
        """SELECT day,coin,side,counts FROM advisor_memory_days
        WHERE uid=%s AND day>=%s""",
        (uid, int(time.time()) // DAY - 364),
    ):
        if (symbols is not None and c not in symbols) or (side and side != s):
            continue
        counts.update(values)
        for key in values:
            dates[key].add(day)
    for key, title in PATTERNS.items():
        if len(dates[key]) < 3:
            continue
        if key.endswith("_hold") and counts[key] * 2 <= counts["total"]:
            continue
        last = datetime.fromtimestamp(max(dates[key]) * DAY, timezone.utc).strftime(
            "%d.%m.%Y"
        )
        result["patterns"].append(
            dict(
                key=key,
                title=title,
                n=counts[key],
                losses=counts[key + "_loss"],
                total=counts["total"],
                days=len(dates[key]),
                last=last,
            )
        )
    return result


def describe(data, goals_only=False, question=""):
    category = None
    if goals_only:
        category = "goal"
    elif re.search(r"ошиб", question, re.I):
        category = "mistake"
    elif re.search(r"привыч", question, re.I):
        category = "habit"
    lines = [
        f"• {x['label']} — {x['body']}"
        for x in data["items"]
        if not category or x["kind"] == category
    ]
    parts = []
    if lines:
        parts.append("С твоих слов\n" + "\n".join(lines[:6]))
        if len(lines) > 6:
            parts.append("Все записи доступны в настройках UCB AI.")
    if not goals_only and data["patterns"]:
        parts.append("Наблюдения BingX за доступную историю до года")
        for x in data["patterns"]:
            parts.append(
                f"• {x['title']} · {x['n']} из {x['total']} закрытий, "
                f"из них с убытком {x['losses']}. Последний случай {x['last']}."
            )
        parts.append("Повторение само по себе не доказывает ошибку или причину убытка.")
    if not parts and category in ("mistake", "habit"):
        return "Пока нет записей на эту тему или подтверждённых повторений в BingX."
    return "\n".join(parts)


def context(data, question):
    """Small, source-labeled context. Never send row identifiers or raw executions."""
    terms = set(re.findall(r"\w{4,}", question.lower()))

    def score(text):
        return sum(term[:5] in text.lower() for term in terms)

    items = sorted(data["items"], key=lambda x: -score(x["body"]))
    selected = []
    for category in LABELS:
        match = next((i for i in items if i["kind"] == category), None)
        if match:
            selected.append(match)
    selected.extend(i for i in items if i not in selected)
    patterns = sorted(data["patterns"], key=lambda x: -score(x["title"]))
    if not selected and not patterns:
        return {}
    return {
        "user_statements": [
            {"type": x["kind"], "text": x["body"]} for x in selected[:5]
        ],
        "historical_observations": [
            {"pattern": x["title"], "last": x["last"]} for x in patterns[:4]
        ],
    }
