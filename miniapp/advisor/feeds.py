"""Fixed sources only. Never download user links, read Telegram channels or send personal search terms."""

import calendar
import json
import os
import re
import time
from datetime import datetime
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
from defusedxml import ElementTree as ET

from .market import COINS, DAY

FOMC = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
CPI = "https://www.bls.gov/schedule/news_release/cpi.htm"
NEWS = "https://eventregistry.org/api/v1/article/getArticles"
SOURCES = {
    "Fed": "https://www.federalreserve.gov/feeds/press_monetary.xml",
    "Ethereum": "https://blog.ethereum.org/en/feed.xml",
    "Solana": "https://status.solana.com/api/v2/incidents.json",
    "FOMC": FOMC,
    "BLS": CPI,
}
ALIASES = {
    "BTC": "bitcoin|btc",
    "ETH": "ethereum|eth",
    "SOL": "solana|sol",
    "DOT": "polkadot|dot",
    "SUI": "sui",
}


def request(source):
    url = SOURCES.get(source, NEWS)
    args = {}
    if source == "NewsAPI.ai":
        args["json"] = {
            "action": "getArticles",
            "keyword": ["Bitcoin", "Ethereum", "Solana", "Polkadot", "Sui blockchain"],
            "keywordOper": "or",
            "articlesSortBy": "date",
            "articlesCount": 50,
            "includeArticleBody": False,
            "apiKey": os.environ["NEWSAPI_AI_KEY"],
        }
    return download(url, **args)


def download(url, *, limit=4000000, timeout=(4, 10), **args):
    method = requests.post if args else requests.get
    with method(
        url,
        headers={"User-Agent": "UCB/1.0 (+https://t.me/ucbtrading_bot)"},
        timeout=timeout,
        allow_redirects=False,
        stream=True,
        **args,
    ) as r:
        if r.status_code != 200:
            raise ValueError("source offline")
        output = bytearray()
        for chunk in r.iter_content(32768):
            output.extend(chunk)
            if len(output) > limit:
                raise ValueError("large feed")
    return output.decode("utf-8-sig")


def local_date(year, month, day, hour=0, minute=0):
    return int(
        datetime(
            year, month, day, hour, minute, tzinfo=ZoneInfo("America/New_York")
        ).timestamp()
    )


def parse(source, raw):
    if source == "FOMC":
        for section in re.finditer(
            r"(20\d\d) FOMC Meetings(.*?)(?=20\d\d FOMC Meetings|\Z)", raw, re.S
        ):
            for month, dates in re.findall(
                r"fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)",
                section[2],
                re.S,
            ):
                match = re.search(r"\d+", dates)
                if not match:
                    continue
                m = list(calendar.month_abbr).index(month[:3])
                yield (
                    local_date(int(section[1]), m, int(match[0])),
                    "Начало заседания ФРС · " + dates.strip("*"),
                    FOMC,
                )
    elif source == "BLS":
        for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", raw, re.I | re.S):
            flat = " ".join(unescape(re.sub("<[^>]+>", " ", row)).split()).replace(
                ".", ""
            )
            m = re.search(
                r"([A-Za-z]{3})[a-z]* (\d+), (20\d\d) (\d+):(\d+) ([AP]M)", flat
            )
            if m:
                ts = local_date(
                    int(m[3]),
                    list(calendar.month_abbr).index(m[1]),
                    int(m[2]),
                    int(m[4]) % 12 + (12 if m[6] == "PM" else 0),
                    int(m[5]),
                )
                yield ts, "США · индекс потребительских цен", CPI
    elif source == "Solana":
        for x in json.loads(raw)["incidents"]:
            yield (
                int(datetime.fromisoformat(x["updated_at"]).timestamp()),
                "Solana · " + x["status"] + " · " + x["name"],
                x["shortlink"],
            )
    elif source == "NewsAPI.ai":
        for x in json.loads(raw)["articles"]["results"]:
            yield (
                int(datetime.fromisoformat(x["dateTime"]).timestamp()),
                x["title"],
                x["url"],
            )
    else:
        if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper():
            raise ValueError("unsupported feed")
        for item in ET.fromstring(raw).iter("item"):
            dt = parsedate_to_datetime(item.findtext("pubDate"))
            yield int(dt.timestamp()), item.findtext("title"), item.findtext("link")


def load(source):
    now = time.time()
    output = []
    for ts, title, url in parse(source, request(source)):
        if (
            not title
            or not url
            or len(url) > 768
            or not now - 92 * DAY < ts < now + 365 * DAY
        ):
            continue
        if (
            urlparse(url).scheme != "https"
            or not urlparse(url).hostname
            or any(c.isspace() for c in url)
        ):
            continue
        coins = [
            c for c in COINS if re.search(r"\b(" + ALIASES[c] + r")\b", title, re.I)
        ]
        if source == "Ethereum":
            coins = ["ETH"]
        output.append(
            dict(
                source=source,
                title=" ".join(title.split())[:210],
                time=ts,
                url=url,
                coins=coins,
                scheduled=source in ("BLS", "FOMC"),
                date_only=source == "FOMC",
                official=source != "NewsAPI.ai",
            )
        )
    return output


def select(items, now, coins=()):
    seen = set()
    stories = []
    for x in sorted(items, key=lambda x: x["time"], reverse=True):
        if not now - DAY * 21 <= x["time"] <= now + DAY * 60 or (
            not x["scheduled"] and x["time"] > now
        ):
            continue
        if coins and x["coins"] and not set(x["coins"]).intersection(coins):
            continue
        key = (x["time"] // DAY, re.sub(r"\W+", "", x["title"].lower()))
        if key in seen or (not x["scheduled"] and x["url"] in seen):
            continue
        seen.update([key, x["url"]])
        stories.append(x)
    future = [x for x in stories if x["time"] > now]
    return future[::-1][:5] + [x for x in stories if x["time"] <= now][:12]
