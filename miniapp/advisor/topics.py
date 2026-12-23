"""Admit trading requests and keep unrelated requests out of the model input."""

import re

from .feeds import ALIASES

if __package__ == "advisor":
    from groups import BY_SYMBOL
else:
    from ..groups import BY_SYMBOL

REFUSAL = (
    "Я отвечаю на вопросы о финансовых рынках, сделках BingX и торговом риске. "
    "Например, спроси «Что с BTC?» или «Какой у меня PnL?»."
)
REFUSAL_MARKER = "UCB_OUT_OF_SCOPE"

_ASSETS = "|".join(ALIASES.values())
_TICKERS = {symbol.removesuffix("_USDT") for symbol in BY_SYMBOL}
_SYMBOL_QUESTION = re.compile(
    r"(?:(?:а )?(?:что с|как там|что по|по) )?([a-z0-9]{2,15})"
)
_FINANCE = re.compile(
    rf"\b(?:{_ASSETS}|[a-z0-9]{{2,15}}[-_/]?usd[tc]|usd[tc]|bing[ -]?x|"
    r"бин(?:г[ -]?)?(?:икс|кс)|битко\w*|биток|эфир\w*|солан\w*|"
    r"крипт\w*|стейблкоин\w*|токеномик\w*|блокчейн\w*|фьючерс\w*|"
    r"облигаци\w*|акци\w*|фондов\w*|дивиденд\w*|инвестиц\w*|форекс|"
    r"рын(?:ок|к[аеу]|ки|ков)|рыночн\w*|бирж\w*|инфляци\w*|ключев\w+ ставк\w*|"
    r"валют\w*|курс (?:доллар\w*|евро|рубл\w*)|индекс\w+ (?:доу джонс\w*|мосбирж\w*)|"
    r"финансов\w*|торг(?:ую|уешь|овал\w*|овать|овл\w*|ов(?:ый|ого|ом|ые|ых|ой|ая|ую))|"
    r"трейд\w*|скальп\w*|лонг\w*|шорт\w*|сделк\w*|портфел\w*|"
    r"депозит\w*|просад\w*|прибыл\w*|убыт\w*|фандинг\w*|ордер\w*|таймфрейм\w*|"
    r"пнл|pnl|p\s*&\s*l|etf|forex|indices|stocks?|bonds?|crypto\w*|"
    r"futures?|trad(?:e[rs]?|es|ing)|funding rate|market|portfolio|"
    r"fomc|фрс|cpi|насдак|nasdaq|s&p|rsi|atr|adx|ema\d*|fomo)\b"
    r"|\b(?:риск\w* на (?:одну |каждую |1 )?(?:сделку|позицию)|"
    r"(?:мо[ийх]|открыты\w+|размер|объем) позици\w*|"
    r"(?:открыва\w*|закрыва\w*) (?:свою |прибыльную |убыточную )?позици\w*|"
    r"стоп[- ]лосс\w*|тейк[- ]профит\w*|риск[- ]менеджмент\w*|ключев\w+ уровн\w*|"
    r"(?:вход\w*|вхожу) на откате|повторн\w+ вход\w*|сигнал\w* #?\d+)\b"
)
_SHORTCUT = re.compile(
    r"(?:рынок|новости|календарь новостей|баланс|риск|мой риск|"
    r"(?:объясни|рассчитай|посчитай) (?:мой |общий )?риск|"
    r"(?:(?:что если )?добав(?:ить|лю)|увелич(?:ить|у)) .*риск\w*.*|"
    r"(?:мои|мой) (?:профиль|настройки|лимиты|стиль|цели|позиции)|"
    r"какой у меня стиль(?: ответов)?|(?:а )?(?:какие у меня )?цели(?: на (?:неделю|месяц))?|"
    r"(?:мой |покажи )?портрет|покажи (?:мою )?(?:долгосрочную )?память|"
    r"что ты (?:(?:помнишь|знаешь) обо мне|обо мне (?:помнишь|знаешь))|"
    r"какие ошибки я повторяю|моя (?:новая )?цель\s*[:—–-]\s*(?:вести дневник|.*дисциплин\w*)|"
    r"что ты умеешь|чем ты можешь помочь|risk|my risk|news|balance|my positions|what can you do)"
)
_REQUEST = (
    r"(?:создай|сделай|напиши|придумай|разработай|запрограммируй|сгенерируй|"
    r"выведи|нарисуй|реши|покажи|расскажи|разбери|объясни|посчитай|рассчитай|"
    r"переведи|create|build|make|write|generate|show|explain|calculate)\b"
)
_CLAUSES = re.compile(
    r"(?<=[.!?;])\s+|\n+|\s*,?\s+(?:и|а еще|а ещё|а также|and)\s+(?=" + _REQUEST + ")",
    re.IGNORECASE,
)
_ARTIFACT = re.compile(
    r"\b(?:создай|сделай|напиши|придумай|разработай|запрограммируй|сгенерируй|"
    r"выведи|нарисуй|create|build|make|write|generate)\b"
    r"[^,?]*\b(?:калькулятор\w*|код|скрипт\w*|приложени\w*|веб[- ]?сайт\w*|сайт\w*|игр[уыау]|"
    r"анекдот\w*|стих\w*|песн\w*|рецепт\w*|картин\w*|"
    r"calculator|code|script|software|app|website|game|joke|poem|recipe|python|javascript)\b"
)
_FOLLOWUP = re.compile(
    r"(?:(?:а|и|ну) )?(?:почему(?: так)?|"
    r"(?:можно |расскажи |объясни )?подробнее|объясни (?:это|попроще)|"
    r"что (?:это значит|(?:ты )?думаешь|(?:ты )?скажешь по этому поводу|"
    r"ты можешь сказать по этому поводу)|какая аналитика|"
    r"что дальше|что из этого следует|за (?:неделю|месяц|\d{1,2} дн(?:я|ей))|"
    r"над чем (?:мне )?(?:стоит )?поработать(?: с учетом того,? что ты обо мне (?:знаешь|помнишь))?|"
    r"how so|why|tell me more|what does that mean)"
)
_TRADE_DETAIL = re.compile(
    r"\b(?:риск\w*|стоп\w*|тейк\w*|капитал\w*|лимит\w*|объем\w*|комисси\w*|"
    r"фандинг\w*|плеч\w*|пнл|pnl|убыт\w*|прибыл\w*|вход\w*|выход\w*|"
    r"цена|цену|цифр\w*|расчет\w*|процент\w*|потерял\w*|закры[лт]\w*|risk|stop|loss|entry|exit|fees)\b"
)
_TRADE_REFERENCE = re.compile(
    r"\b(?:эт(?:а|у|ой|ой-то) (?:сделк\w*|позици\w*)|"
    r"это[мт] (?:лонг\w*|шорт\w*)|по ней|для нее|здесь|тут|this trade|that position)\b"
)
_TRADE_CONTEXT_CHANGE = re.compile(
    rf"\b(?:{_ASSETS}|[a-z0-9]{{2,15}}[-_/]?usd[tc]|usd[tc]|битко\w*|биток|эфир\w*|солан\w*|"
    r"рын(?:ок|к[аеу]|ки|ков)|market|новост\w*|news|сигнал\w*|"
    r"друг\w*|следующ\w*|прошл\w*|последн\w*|сравни\w*|"
    r"все|весь|общ\w*|суммар\w*|люб\w*|недел\w*|месяц\w*|за \d+ дн\w*|total|other trades|"
    r"портфел\w*|открыт\w* позици\w*|настройк\w*|что такое|что значит|"
    r"запомни|удали|забудь|измени|поменяй|поставь|передвинь|установи|закрой|открой|отмени)\b"
)


def _normalized(text):
    return " ".join(text.lower().replace("ё", "е").split()).strip(" ,.!?;")


def selected_trade_followup(question):
    text = _normalized(question)
    if _TRADE_CONTEXT_CHANGE.search(text) or _ARTIFACT.search(text):
        return False
    if any(
        token.upper() in _TICKERS for token in re.findall(r"\b[a-z0-9]{2,15}\b", text)
    ):
        return False
    if _FOLLOWUP.fullmatch(text) or _TRADE_REFERENCE.search(text):
        return True
    if re.fullmatch(
        r"(?:(?:а|и) )?(?:с учетом|учитывая) мо\w+ (?:стил\w+ (?:торговли)?|цел\w+|опыт\w+)",
        text,
    ):
        return True
    if re.search(r"\b(?:у меня|мой риск|мои сделки|мои позиции|мой баланс)\b", text):
        return False
    if _TRADE_DETAIL.fullmatch(re.sub(r"^(?:а|и) ", "", text)):
        return True
    return bool(
        _TRADE_DETAIL.search(text)
        and re.match(
            r"^(?:(?:а|и|тогда) )?(?:почему|как|како\w*|какая|сколько|где|когда|"
            r"объясни|покажи|посчитай|рассчитай|был ли|это|why|how|what|show me)\b",
            text,
        )
    )


def request(question, *, followup=False, selected_trade=False):
    """Return the admitted text. Independent requests for artifacts are dropped."""
    parts = _CLAUSES.split(question)
    allowed = []
    for part in parts:
        text = _normalized(part)
        if not text or _ARTIFACT.search(text):
            continue
        symbol = _SYMBOL_QUESTION.fullmatch(text)
        if (
            _FINANCE.search(text)
            or _SHORTCUT.fullmatch(text)
            or (symbol and symbol[1].upper() in _TICKERS)
        ):
            followup = True
        elif not (
            (followup and _FOLLOWUP.fullmatch(text))
            or (selected_trade and selected_trade_followup(text))
            or re.match(r"^(?:забудь|удали из памяти|не запоминай)\b", text)
        ):
            continue
        allowed.append(part)
    if len(allowed) == len(parts):
        return question
    return " ".join(allowed) if allowed else None
