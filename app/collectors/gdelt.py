"""GDELT DOC API collection for broad public-news trend signals."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx

from app.config import STORAGE_DIR
from app.schemas import FeedArticle, SourceConfig
from app.utils.dates import parse_datetime, utc_now
from app.utils.text import normalize_url

GDELT_DOC_API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
DEFAULT_QUERY = "(fashion OR sneaker OR streetwear)"
BACKOFF_PATH = STORAGE_DIR / "gdelt_backoff.json"
BACKOFF_MINUTES = 60


def collect_gdelt_source(
    source: SourceConfig, hours: int, limit: int | None = None
) -> list[FeedArticle]:
    """Collect broad fashion-news mentions from the public GDELT DOC API."""
    if _is_backing_off(BACKOFF_PATH):
        return []

    max_records = min(limit or 50, 250)
    try:
        response = httpx.get(
            source.feed_url or GDELT_DOC_API_URL,
            params={
                "query": source.query or DEFAULT_QUERY,
                "mode": "artlist",
                "format": "json",
                "maxrecords": max_records,
                "sort": "DateDesc",
                "timespan": _timespan(hours),
            },
            timeout=20,
        )
    except httpx.HTTPError:
        raise
    if response.status_code == 429:
        _write_backoff(BACKOFF_PATH, BACKOFF_MINUTES)
    response.raise_for_status()
    payload = response.json()
    articles: list[FeedArticle] = []
    for item in payload.get("articles", []):
        if not isinstance(item, dict):
            continue
        article = _parse_gdelt_article(item, source)
        if article is None:
            continue
        articles.append(article)
        if limit and len(articles) >= limit:
            break
    return articles


def _parse_gdelt_article(item: dict[str, Any], source: SourceConfig) -> FeedArticle | None:
    url = normalize_url(str(item.get("url") or ""))
    title = str(item.get("title") or "").strip()
    if not url or not title:
        return None

    published_at = parse_datetime(str(item.get("seendate") or item.get("date") or ""))
    publisher = str(item.get("sourceCommonName") or item.get("domain") or "").strip()
    summary_parts = [
        f"GDELT broad-news signal via {publisher}" if publisher else "GDELT broad-news signal",
        str(item.get("language") or "").strip(),
        str(item.get("sourceCountry") or "").strip(),
    ]
    summary = " · ".join(part for part in summary_parts if part)
    image_url = str(item.get("socialimage") or item.get("image") or "").strip() or None
    return FeedArticle(
        source_name=source.name,
        source_url=source.homepage_url,
        title=title,
        url=url,
        published_at=published_at.isoformat() if published_at else None,
        summary=summary,
        image_url=image_url,
    )


def _timespan(hours: int) -> str:
    if hours < 24:
        return f"{max(1, hours)}h"
    days = max(1, int(timedelta(hours=hours).days))
    return f"{days}d"


def _is_backing_off(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    retry_after = parse_datetime(str(payload.get("retry_after") or ""))
    if retry_after is None:
        return False
    return retry_after > utc_now()


def _write_backoff(path: Path, minutes: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    retry_after = utc_now() + timedelta(minutes=minutes)
    path.write_text(
        json.dumps({"retry_after": retry_after.isoformat()}, ensure_ascii=True),
        encoding="utf-8",
    )
