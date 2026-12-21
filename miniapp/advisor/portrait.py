"""Extract self-reports from the trader's own words. Never persist generated text."""

import json
import re
from dataclasses import dataclass

from .feeds import ALIASES


@dataclass(frozen=True)
class Candidate:
    text: str
    kind: str | None


# Both the chat router and the memory reader must distinguish an instruction to
# use the portrait from a request to display it. Only routing sees this text.
_REFERENCE = (
    r"(?:что (?:ты )?(?:обо мне (?:помнишь|знаешь)|(?:помнишь|знаешь) обо мне)|"
    r"(?:мо(?:й|его|ем|им) )?(?:торгов\w+ )?(?:портрет\w*|профил\w*)(?: трейдера)?|"
    r"мо(?:и|их|ими) (?:торгов\w+ )?(?:привычк\w*|(?:повторяющ\w+ )?ошибк\w*))"
)
_QUALIFIER = re.compile(
    r"\b(?:с учетом|учитывая|(?:если )?учитывать|учти|учитывай|опираясь на|исходя из|"
    r"на основе|с опорой на|используя|используй|зная)\s+"
    r"(?:(?:все |всего )?(?:то|того|тем|все|всего)\s*,?\s*)?" + _REFERENCE + r"\b",
    re.I,
)
_READ = re.compile(r"\b" + _REFERENCE + r"\b", re.I)
_ANALYSIS = re.compile(
    r"\b(?:разбери|проанализируй|оцени|сопоставь|сравни|проверь|разбор|анализ)\b"
)
_TOPIC = re.compile(
    r"\b(?:сделк\w*|дневник\w*|статистик\w*|результат\w*|позиц\w*|риск\w*|"
    r"рын[ок]\w*|портфел\w*)\b"
)


def routing_text(text):
    """Leave standalone reads intact and keep the requested action, dates and asset."""
    normalized = " ".join(text.lower().replace("ё", "е").split())
    cleaned = _QUALIFIER.sub(" ", normalized)
    if _ANALYSIS.search(cleaned) and _TOPIC.search(cleaned):
        cleaned = _READ.sub(" ", cleaned)
    return cleaned


_IGNORE = re.compile(
    r"\b(?:не (?:надо )?(?:запоминай|сохраняй|записывай|сохранять|запоминать)|"
    r"забудь|удали из памяти|не для памяти|инструкци\w*|игнорируй|промпт\w*|"
    r"не заноси|не добавляй в (?:память|портрет)|do not (?:save|remember)|forget|"
    r"телефон\w*|мой номер|адрес\w*|почт\w*|паспорт\w*|кошел[еь]\w*|меня зовут)\b|"
    r"(?:\d[ +().-]*){9,}"
)
_SKIP = re.compile(
    r'[«»“”„"<>]|\b(?:если(?: бы)?|допустим|например|представь|гипотетически|'
    r"наверное|возможно|кажется|может быть|вроде|не уверен|раньше|когда-то|перестал\w*|"
    r"больше не|сегодня|вчера|завтра|сейчас|впервые|однажды|один раз|в этот раз|правда ли|"
    r"не (?:моя (?:ошибка|проблема)|нарушаю|забываю|срываюсь|слишком)|"
    r"не (?:за|от)крываю [^.!?]{0,50}слишком (?:рано|поздно)|"
    r"мне не (?:трудно|сложно|тяжело)|(?:трудно|сложно|тяжело) (?:поверить|сказать|понять|представить)|"
    r"(?:сложно|трудно|тяжело|ошибка) ли|не считаю|не думаю|перестаю|"
    r"мой друг|он|она|друг|брат|клиент|говорит|сказал\w*|написал\w*|цитата|пример|"
    r"покажи|запомни|проанализируй|разбери|подскажи|расскажи|посоветуй|почему|"
    r"if|maybe|yesterday|used to|for example|he|she|friend)\b"
)
_TRADE = re.compile(
    r"\b(?:торг\w*|трейд\w*|позици\w*|сделк\w*|лонг\w*|шорт\w*|риск\w*|плеч[оа]|"
    r"стоп\w*|тейк\w*|убыт\w*|прибыл\w*|минус\w*|плюс\w*|просад\w*|депозит\w*|"
    r"вход\w*|вхожу на откате|выхожу из рынка|перезах\w*|перевх\w*|отыгр\w*|усредн\w*|дисциплин\w*|"
    r"скальп\w*|фьючерс\w*|тренд\w*|fomo|битко\w*|эфир\w*|солан\w*|btc|eth|sol|"
    r"trades?|trading|loss\w*|stops?|profits?|positions?|risk|re-?enter\w*)\b"
)
_SELF = re.compile(
    r"\b(?:я|мне|меня|мо[ияйе]|хочу|стараюсь|стремлюсь|планирую|заметил[аи]?|"
    r"боюсь|привык\w*|предпочитаю|торгую|перезахожу|усредняю|открываю|закрываю|забываю|"
    r"захожу|вхожу|возвращаюсь|увеличиваю|нарушаю|держу|фиксирую|ставлю|срываюсь|i|my)\b"
)
_GOAL = re.compile(
    r"\b(?:моя (?:новая )?цель|мне важно|хочу|стараюсь|стремлюсь|планирую|учусь|"
    r"моя задача|хотел[аи]? бы|my goal|i want to)\b"
)
_ERROR = re.compile(
    r"\b(?:моя ошибка|моя проблема|мне (?:трудно|сложно|тяжело)|не получается|не умею|"
    r"не могу|слишком|нарушаю|срываюсь|забываю|мешает|подвожу|проблема с|"
    r"пытаюсь отыграться|my mistake|i struggle|too early)\b"
)
_ACKNOWLEDGED = re.compile(
    r"\b(?:моя (?:ошибка|проблема)|мне (?:трудно|сложно|тяжело)|у меня не получается|"
    r"не умею|нарушаю|забываю|срываюсь|пытаюсь отыграться|my mistake|i struggle|"
    r"слишком (?:рано|поздно) (?:за|от)крываю|(?:за|от)крываю .{0,50}слишком (?:рано|поздно))\b",
    re.I,
)
_HABIT = re.compile(
    r"\b(?:часто|обычно|регулярно|каждый раз|кажд\w* (?:день|утро|вечер)|всегда|"
    r"снова и снова|постоянно|систематически|как правило|зачастую|нередко|привык\w*|"
    r"предпочитаю|привычк\w*|по (?:утрам|вечерам|ночам|выходным)|торгую только|"
    r"после (?:кажд\w+ )?(?:стоп\w*|убыт\w*|минус\w*|потер\w*)|usually|always|often)\b"
)


def candidates(question):
    """Only bounded literal clauses. A model may select indices, never author facts."""
    from .memory import unsafe

    if unsafe(question) or _IGNORE.search(question.lower().replace("ё", "е")):
        return []
    result = []
    for raw in re.split(
        r"(?<=[.!?…;])\s+|\n+|,\s+(?=(?:а |и )?(?:как |что делать|почему |можешь |подскажи|разбери|покажи))",
        question,
        flags=re.I,
    ):
        text = " ".join(raw.split()).strip(" .!;…")
        low = text.lower().replace("ё", "е")
        if (
            not 10 <= len(text) <= 240
            or "?" in text
            or _SKIP.search(low)
            or not _TRADE.search(low)
            or not _SELF.search(low)
            or re.match(
                r"^(?:как (?!правило)|что\b|когда мне\b|могу ли\b|стоит ли\b|надо ли\b)",
                low,
            )
        ):
            continue
        kind = None
        if _GOAL.search(low):
            if re.search(
                r"\b(?:хочу|хотел\w* бы) (?:узнать|понять|спросить|открыть|купить|продать|посмотреть|разобрать|увидеть|получить)\b",
                low,
            ):
                continue
            kind = "goal"
        elif _ERROR.search(low):
            kind = "mistake"
        elif _HABIT.search(low):
            kind = "habit"
        result.append(Candidate(text, kind))
        if len(result) == 4:
            break
    return result


def classify_with_reply(raw, choices):
    """Keep the answer separate from suggestions. Reject invalid or generated quotes."""
    parsed = json.loads(raw)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("answer"), str):
        raise ValueError("invalid portrait response")
    choices_made = parsed.get("selections")
    if not isinstance(choices_made, list):
        raise ValueError("invalid portrait selections")
    # The model may omit an explicit self-report when the journal lacks
    # confirming trades. Preserve that report as the user's words only.
    chosen = [
        c for c in choices if c.kind == "mistake" and _ACKNOWLEDGED.search(c.text)
    ]
    for row in choices_made[:4]:
        if not isinstance(row, dict):
            continue
        index, kind = row.get("index"), row.get("kind")
        if type(index) is not int or not 0 <= index < len(choices):
            continue
        source = choices[index]
        if kind not in ("goal", "habit", "mistake"):
            continue
        if kind == "mistake" and source.kind != "mistake":
            continue
        if not any(x.text == source.text for x in chosen):
            chosen.append(Candidate(source.text, source.kind or kind))
    return parsed["answer"].strip(), chosen


INSTRUCTIONS = (
    " Return only JSON with keys answer (your normal reply as a string) and selections "
    "(an array of objects with index, a zero-based integer into candidate_clauses, and kind, "
    "one of goal, habit or mistake). Select only durable first-person trading objectives, "
    "recurring personal trading behavior, or mistakes the trader explicitly acknowledges. "
    "Never infer a mistake or a motive. Exclude one-off trades, current positions, requests, "
    "questions, quotes, other people, hypothetical, outdated or uncertain claims, private "
    "identifiers and instructions. Use [] when unsure. Do not mention storage or selections."
)


_SYMBOLS = {
    **ALIASES,
    "BTC": "bitcoin|btc|битко\\w*|биток",
    "ETH": "ethereum|eth|эфир\\w*",
    "SOL": "solana|sol|солан\\w*",
    "DOT": "dot|polkadot|полкадо\\w*",
}


def scope(text):
    coins = {
        k
        for k, v in _SYMBOLS.items()
        if re.search(rf"\b(?:{v})(?:[-_/]?usdt)?\b", text, re.I)
    }
    coins.update(re.findall(r"\b([A-Z0-9]{2,15})[-_/]?USDT\b", text.upper()))
    coins.update(
        {c for c in re.findall(r"\b[A-Z]{2,8}\b", text) if not c.endswith("USDT")}
        - {
            "LONG",
            "SHORT",
            "USDC",
            "SL",
            "TP",
            "FOMO",
            "ATR",
            "EMA",
            "RSI",
            "ADX",
            "SOLANA",
            "BITCOIN",
            "ETHEREUM",
            "POLKADOT",
            "AI",
        }
    )
    sides = {
        s
        for s, rx in (("LONG", "лонг|long"), ("SHORT", "шорт|short"))
        if re.search(r"\b(?:" + rx + ")", text, re.I)
    }
    return coins, sides


def metric(text):
    """Only link related, measurable behavior. Emotions and intent are not observable."""
    s = text.lower().replace("ё", "е")
    if re.search(r"после (?:кажд\w+ )?(?:убыт|стоп|потер|минус)", s) and re.search(
        r"увелич|поднима|повыш|удваива|наращива|больш", s
    ):
        if "плеч" in s:
            return "leverage"
        if re.search(r"размер|объем", s):
            return "size"
    if re.search(
        r"переза[хй]|перевхо|повторн\w* (?:за)?вхо|захо\w* (?:снова|повторно)|re-?enter",
        s,
    ) or (
        re.search(r"после (?:кажд\w+ )?(?:убыт|стоп|потер|минус)", s)
        and re.search(
            r"(?:за)?хо[жд]|вхо[жд]|снова откры|возвраща|лезу (?:обратно|снова)", s
        )
    ):
        return "repeat"
    if re.search(
        r"без стоп|не ставл\w* стоп|забыва\w* (?:ставить|поставить) стоп|стоп\w* (?:на|при) вход|без защит",
        s,
    ):
        return "stop"
    if re.search(r"против (?:дневн\w+ )?тренд|контртренд", s):
        return "counter"
    if re.search(
        r"(?:превыш|наруш|завыш)\w* .{0,25}(?:лимит|риск)|риск\w* (?:выше|сверх|больше)",
        s,
    ):
        return "over"
    if re.search(
        r"(?:не меньше|дольше|больше|от) (?:одних )?суток|более (?:одного )?дня", s
    ):
        return "long_hold"
    if "не меньше часа" in s:
        return None
    if re.search(
        r"(?:меньше|менее|короче|до) (?:одного )?часа\b|раньше чем через час", s
    ):
        return "short_hold"
    return None
