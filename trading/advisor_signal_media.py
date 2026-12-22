"""GDELT headline metadata and paired comparisons for the signal experiment."""

import html
import io
import os
import re
import time
import zipfile
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from miniapp.advisor import store

CACHE = "advisor_signal_media"
DATASET = {"name": "The GDELT Project", "url": "https://www.gdeltproject.org/"}
ARCHIVES = "https://data.gdeltproject.org/gdeltv2/"
COINS = {
    "BTC": re.compile(r"\b(?:bitcoin|btc)\b", re.I),
    "ETH": re.compile(
        r"\bethereum\b|(?=.*\b(?:crypto|bitcoin|price|staking|etf|token|blockchain)\w*\b)"
        r".*\b(?:ether|(?-i:ETH))\b",
        re.I,
    ),
    "SOL": re.compile(
        r"\bsolana\b(?! beach)|(?=.*\b(?:crypto|bitcoin|price|staking|etf|token|blockchain)\w*\b)"
        r".*\b(?-i:SOL)\b",
        re.I,
    ),
}
# Publisher policies expressly restricting automated or AI reuse.
EXCLUDED_DOMAINS = frozenset(
    {
        "coindesk.com",
        "cointelegraph.com",
        "cryptobriefing.com",
        "cryptoslate.com",
        "dlnews.com",
        "theblock.co",
        "theblock.pro",
    }
)
DAY = 86400
ARCHIVE_INTERVAL = 900
BACKFILL_BATCHES = 24
USER_AGENT = "UCBTradingBot media research (+https://t.me/ucbtrading_bot)"


def enabled():
    return os.getenv("UCB_AI_SHADOW_MEDIA") == "1"


def headlines(coin, articles, now):
    """Keep directly relevant headlines and GDELT's observation time, not article text."""
    seen, output = set(), []
    pattern = COINS[coin]
    for article in articles:
        if not isinstance(article, dict):
            continue
        try:
            title = " ".join(article["title"].split())
            site = urlsplit(article["url"])
            domain = site.hostname
            indexed = (
                datetime.strptime(article["seendate"], "%Y%m%dT%H%M%SZ")
                .replace(tzinfo=timezone.utc)
                .timestamp()
            )
        except (AttributeError, TypeError, KeyError, ValueError):
            continue
        if (
            site.scheme != "https"
            or not domain
            or site.username
            or site.password
            or len(site.geturl()) > 800
            or any(c.isspace() for c in site.geturl())
            or any(domain == x or domain.endswith("." + x) for x in EXCLUDED_DOMAINS)
            or not now - DAY <= indexed <= now
            or not pattern.search(title)
        ):
            continue
        url = site.geturl()
        key = re.sub(r"\W+", "", title.casefold())
        if url in seen or key in seen:
            continue
        seen.update((url, key))
        output.append(
            {
                "title": title[:210],
                "url": url,
                "publisher": domain,
                "indexed_at": int(indexed),
            }
        )
        if len(output) >= 10:
            break
    return output


def _get(path, limit):
    with requests.get(
        ARCHIVES + path,
        headers={"User-Agent": USER_AGENT},
        timeout=(4, 18),
        allow_redirects=False,
        stream=True,
    ) as response:
        response.raise_for_status()
        raw = io.BytesIO()
        for chunk in response.iter_content(65536):
            raw.write(chunk)
            if raw.tell() > limit:
                raise ValueError("feed_too_large")
        raw.seek(0)
        return raw


def _latest():
    index = _get("lastupdate.txt", 16384).getvalue().decode()
    match = re.search(
        r"(?m)^\d+ \w{32} https?://data\.gdeltproject\.org/gdeltv2/(\d{14})\.gkg\.csv\.zip$",
        index.strip(),
    )
    if not match:
        raise ValueError("invalid_gdelt_index")
    return int(
        datetime.strptime(match[1], "%Y%m%d%H%M%S")
        .replace(tzinfo=timezone.utc)
        .timestamp()
    )


def fetch(batch):
    """Read the GKG 2.0 page-title field of one published bulk update."""
    published = datetime.fromtimestamp(batch, timezone.utc)
    name = published.strftime("%Y%m%d%H%M%S") + ".gkg.csv"
    raw = _get(name + ".zip", 16 * 1024**2)
    rows = {coin: [] for coin in COINS}
    with zipfile.ZipFile(raw) as archive:
        if (
            archive.namelist() != [name]
            or archive.getinfo(name).file_size > 100 * 1024**2
        ):
            raise ValueError("invalid_gdelt_archive")
        with archive.open(name) as batch_rows:
            for line in batch_rows:
                fields = line.split(b"\t", 26)
                if len(fields) != 27:
                    continue
                match = re.search(
                    rb"<PAGE_TITLE>([^<]{1,2500})</PAGE_TITLE>", fields[26]
                )
                if not match:
                    continue
                title = html.unescape(match[1].decode("utf-8", errors="replace"))
                relevant = [
                    coin for coin, pattern in COINS.items() if pattern.search(title)
                ]
                if relevant:
                    row = {
                        "title": title,
                        "url": fields[4].decode("utf-8", errors="replace"),
                        "seendate": published.strftime("%Y%m%dT%H%M%SZ"),
                    }
                    for coin in relevant:
                        rows[coin].append(row)
    now = time.time()
    return {coin: headlines(coin, items, now) for coin, items in rows.items()}


def refresh(connect):
    """Consume at most one published batch per tick. Retain only recent matches."""
    now = int(time.time())
    with connect() as db:
        cache = store.cache(db, CACHE, 3 * DAY) or {"feeds": {}, "batches": []}
    if cache.get("retry_after", 0) > now:
        return None
    downloaded = {batch for batch in cache["batches"] if batch >= now - DAY}
    misses = cache.get("missing_batches", {})
    if isinstance(misses, list):
        misses = {str(batch): now + 300 for batch in misses}
    misses = {key: expires for key, expires in misses.items() if expires > now}
    excluded = downloaded | {int(key) for key in misses}
    batch = None
    try:
        if now - cache.get("index_checked_at", 0) >= 120:
            cache.update(latest=_latest(), index_checked_at=now)
        # The upstream index can already advertise the next quarter-hour.
        latest = min(cache["latest"], now // ARCHIVE_INTERVAL * ARCHIVE_INTERVAL)
        if not now - 55 * 60 <= latest <= now:
            raise ValueError("stale_gdelt_index")
        batch = next(
            (
                latest - i * ARCHIVE_INTERVAL
                for i in range(BACKFILL_BATCHES)
                if latest - i * ARCHIVE_INTERVAL not in excluded
            ),
            None,
        )
        if batch is None:
            if cache["index_checked_at"] == now:
                with connect() as db:
                    store.put_cache(db, CACHE, cache)
            return None
        items = fetch(batch)
    except (requests.RequestException, ValueError, zipfile.BadZipFile) as exc:
        response = getattr(exc, "response", None)
        retry = response.headers.get("Retry-After", "") if response is not None else ""
        delay = max(300, int(retry)) if retry.isdigit() else 300
        status = getattr(response, "status_code", None)
        if status == 404 and batch is not None:
            # GDELT's index can become visible before its newest object does.
            # Try the previous archive on the next tick and retry this one later.
            misses[str(batch)] = now + (120 if batch == latest else 900)
            cache.pop("error", None)
            cache.pop("retry_after", None)
        else:
            cache.update(
                error=f"http_{status}"
                if status
                else (str(exc) if type(exc) is ValueError else type(exc).__name__),
                retry_after=now + delay,
            )
    else:
        observed = time.time()
        downloaded.add(batch)
        cache["batches"] = sorted(downloaded)
        for coin, articles in items.items():
            previous = cache["feeds"].get(coin, [])
            unique = {
                row["url"]: row
                for row in previous
                if observed - DAY <= row["indexed_at"]
            }
            known_titles = {row["title"].casefold() for row in unique.values()}
            for row in articles:
                if (
                    row["url"] not in unique
                    and row["title"].casefold() not in known_titles
                ):
                    unique[row["url"]] = {**row, "retrieved_at": observed}
                    known_titles.add(row["title"].casefold())
            cache["feeds"][coin] = sorted(
                unique.values(), key=lambda row: row["indexed_at"], reverse=True
            )[:30]
        cache.pop("error", None)
        cache.pop("retry_after", None)
    with connect() as db:
        cache["missing_batches"] = misses
        store.put_cache(db, CACHE, cache)
    return {
        "batch": batch,
        "error": cache.get("error"),
        "missing_archive": batch is not None and str(batch) in misses,
        **coverage(cache),
    }


def snapshot(db, coin, observed_at):
    cache = store.cache(db, CACHE, 3600) or {}
    observed = observed_at.timestamp()
    if not 0 <= observed - max(cache.get("batches", []), default=0) <= 55 * 60:
        return {}
    items = [
        row
        for row in cache.get("feeds", {}).get(coin, [])
        if observed - DAY <= row["indexed_at"] <= observed
        and row["retrieved_at"] <= observed
    ]
    return {
        f"media-{i}": {**row, "indexed_by": DATASET}
        for i, row in enumerate(items[:6], 1)
    }


def coverage(cache):
    now = time.time()
    return {
        "feed": DATASET,
        "coins": {
            coin: {
                "fresh": 0 <= now - max(cache.get("batches", []), default=0) <= 55 * 60,
                "headlines": sum(
                    now - DAY <= item["indexed_at"] <= now for item in rows
                ),
            }
            for coin in COINS
            for rows in (cache.get("feeds", {}).get(coin, []),)
        },
    }


def compare_next(connect, review):
    """Reuse the frozen market and official news. Only add the captured media."""
    with connect() as db, db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """WITH next AS (
                 SELECT m.signal_id,m.attempt,r.context
                 FROM advisor_signal_media_reviews m
                 JOIN advisor_signal_shadow_reviews r USING(signal_id,attempt)
                 WHERE m.decision IS NULL AND m.calls < 2
                   AND r.decided_at > NOW()-INTERVAL '10 minutes'
                   AND (m.claimed_at IS NULL OR m.claimed_at < NOW()-INTERVAL '90 seconds')
                 ORDER BY r.decided_at FOR UPDATE OF m SKIP LOCKED LIMIT 1
               )
               UPDATE advisor_signal_media_reviews m
               SET calls=m.calls+1, claimed_at=clock_timestamp()
               FROM next WHERE m.signal_id=next.signal_id AND m.attempt=next.attempt
               RETURNING m.signal_id,m.attempt,m.claimed_at,m.headlines,next.context"""
        ).fetchone()
    if row is None:
        return None
    packet = row["context"]
    packet["news"] = packet["news"] | row["headlines"]
    try:
        decision, reason, evidence = review(packet)
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        decision, reason, evidence = (
            "unavailable",
            f"http_{status}" if status else type(exc).__name__,
            [],
        )
    with connect() as db:
        db.execute(
            """UPDATE advisor_signal_media_reviews
               SET decision=%s,reason=%s,evidence=%s,decided_at=clock_timestamp()
               WHERE signal_id=%s AND attempt=%s AND claimed_at=%s AND decision IS NULL""",
            (
                decision,
                reason,
                Jsonb(evidence),
                row["signal_id"],
                row["attempt"],
                row["claimed_at"],
            ),
        )
    return decision


def comparison(db):
    rows = db.execute(
        """SELECT split_part(c.symbol,'_',1), m.signal_id, r.decision, m.decision,
                  m.evidence, m.headlines,
                  greatest(r.decided_at,m.decided_at) < least(c.entry_hit_at,c.entry_expires_at)
           FROM advisor_signal_media_reviews m
           JOIN advisor_signal_shadow_reviews r USING(signal_id,attempt)
           JOIN advisor_signal_shadow_candidates c USING(signal_id)"""
    ).fetchall()
    result = coverage(store.cache(db, CACHE, 3 * DAY) or {})
    for coin, totals in result["coins"].items():
        matches = [row for row in rows if row[0] == coin]
        pairs = [row for row in matches if row[3] in ("send", "wait", "skip")]
        changes = [row for row in pairs if row[2] != row[3]]
        totals.update(
            paired_reviews=len(pairs),
            distinct_signals=len({row[1] for row in pairs}),
            changed=len(changes),
            cited_media_changes=sum(
                any(item in row[5] for item in row[4]) for row in changes
            ),
            both_before_entry=sum(bool(row[6]) for row in pairs),
            pending_or_unavailable=len(matches) - len(pairs),
            transitions=dict(Counter(f"{row[2]} -> {row[3]}" for row in pairs)),
        )
    return result
