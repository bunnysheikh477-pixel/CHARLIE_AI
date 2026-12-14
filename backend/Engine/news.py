"""Daily news headlines for Wanda.

Fetches a small, cache-friendly set of headlines from Google News RSS using only
the Python standard library. No API key is required and every failure degrades
to an empty result so the UI can show a friendly message instead of crashing.
"""

from __future__ import annotations

import html
import logging
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 15 * 60

TOPICS: dict[str, str] = {
    "world": "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en",
    "pakistan": "https://news.google.com/rss/search?q=Pakistan&hl=en-IN&gl=IN&ceid=IN:en",
    "india": "https://news.google.com/rss/search?q=India&hl=en-IN&gl=IN&ceid=IN:en",
    "tech": "https://news.google.com/rss/search?q=technology&hl=en-IN&gl=IN&ceid=IN:en",
    "business": "https://news.google.com/rss/search?q=business+economy&hl=en-IN&gl=IN&ceid=IN:en",
    "sports": "https://news.google.com/rss/search?q=sports&hl=en-IN&gl=IN&ceid=IN:en",
    "ai": "https://news.google.com/rss/search?q=artificial+intelligence&hl=en-IN&gl=IN&ceid=IN:en",
}

_cache: dict[str, tuple[float, dict[str, Any]]] = {}

_TAG_RE = re.compile(r"<[^>]+>")


def _clean(text: str) -> str:
    value = html.unescape(_TAG_RE.sub("", text or ""))
    return re.sub(r"\s+", " ", value).strip()


def _iso_date(value: str) -> str:
    if not value:
        return ""
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except Exception:
        return value


def _feed_url(topic: str) -> str:
    key = (topic or "world").strip().lower()
    if key in TOPICS:
        return TOPICS[key]
    # Treat anything else as a custom search query.
    query = urllib.parse.quote_plus(key or "world")
    return (
        "https://news.google.com/rss/search?q="
        f"{query}&hl=en-IN&gl=IN&ceid=IN:en"
    )


def _fetch(url: str, limit: int) -> list[dict[str, str]]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "VisionAssistant/2.0 (+https://localhost)",
            "Accept": "application/rss+xml, application/xml, text/xml",
        },
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        raw = response.read()

    root = ET.fromstring(raw)
    items: list[dict[str, str]] = []
    for item in root.findall(".//item"):
        title = _clean(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        published = _iso_date(item.findtext("pubDate") or "")
        source_node = item.find("source")
        source = _clean(
            (source_node.text if source_node is not None else "")
            or item.findtext("author")
            or ""
        )
        if not title:
            continue
        # Google News often appends " - Source" to titles; trim the duplicate.
        if " - " in title and source and title.endswith(f" - {source}"):
            title = title[: -(len(source) + 3)].strip()
        items.append(
            {
                "title": title,
                "source": source,
                "link": link,
                "published": published,
            }
        )
        if len(items) >= limit:
            break
    return items


def get_daily_news(
    topic: str = "world", limit: int = 8, *, force: bool = False
) -> dict[str, Any]:
    """Return cached headlines for ``topic``.

    The response shape matches :class:`backend.server.schemas.NewsResponse`.
    """
    key = (topic or "world").strip().lower()
    limit = max(1, min(int(limit or 8), 20))
    now = datetime.now(timezone.utc).timestamp()

    cached = _cache.get(key)
    from backend.Engine import privacy

    if privacy.is_enabled():
        if cached:
            payload = dict(cached[1])
            payload["items"] = payload["items"][:limit]
            payload["error"] = "Privacy Mode is on; showing cached headlines only."
            return payload
        return {
            "success": False,
            "topic": key,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
            "items": [],
            "error": "Privacy Mode is on; live news is disabled.",
        }

    if cached and not force and now - cached[0] < CACHE_TTL_SECONDS:
        payload = dict(cached[1])
        payload["items"] = payload["items"][:limit]
        return payload

    try:
        items = _fetch(_feed_url(key), limit)
        payload = {
            "success": True,
            "topic": key,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
            "items": items,
            "error": "",
        }
        _cache[key] = (now, payload)
        return dict(payload)
    except Exception as exc:
        logger.warning("Could not fetch news for %s: %s", key, exc)
        if cached:
            payload = dict(cached[1])
            payload["items"] = payload["items"][:limit]
            payload["error"] = "Showing cached headlines; the news feed is unreachable."
            return payload
        return {
            "success": False,
            "topic": key,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
            "items": [],
            "error": "Could not fetch the news feed. Check the internet connection.",
        }


def list_topics() -> list[str]:
    return list(TOPICS.keys())
