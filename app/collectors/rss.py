"""RSS feed collection."""

from __future__ import annotations

import logging
from datetime import timedelta

import feedparser

from app.collectors.gdelt import collect_gdelt_source
from app.schemas import FeedArticle, SourceConfig
from app.utils.dates import parse_datetime, utc_now
from app.utils.text import normalize_url


def collect_source(source: SourceConfig, hours: int, limit: int | None = None) -> list[FeedArticle]:
    if source.type.casefold() == "gdelt":
        return collect_gdelt_source(source, hours=hours, limit=limit)

    parsed = feedparser.parse(source.feed_url)
    cutoff = utc_now() - timedelta(hours=hours)
    articles: list[FeedArticle] = []
    for entry in parsed.entries:
        url = normalize_url(getattr(entry, "link", ""))
        title = str(getattr(entry, "title", "")).strip()
        if not url or not title:
            continue
        published_raw = str(
            getattr(entry, "published", "")
            or getattr(entry, "updated", "")
            or getattr(entry, "created", "")
        )
        published_at = parse_datetime(published_raw)
        if published_at and published_at < cutoff:
            continue
        summary = str(getattr(entry, "summary", "") or getattr(entry, "description", "") or "")
        image_url = _entry_image(entry)
        articles.append(
            FeedArticle(
                source_name=source.name,
                source_url=source.homepage_url,
                title=title,
                url=url,
                published_at=published_at.isoformat() if published_at else None,
                summary=summary,
                image_url=image_url,
            )
        )
        if limit and len(articles) >= limit:
            break
    return articles


def collect_sources(
    sources: list[SourceConfig], hours: int, limit: int | None = None
) -> list[FeedArticle]:
    enabled = [source for source in sources if source.enabled]
    collected: list[FeedArticle] = []
    per_source_limit = _per_source_limit(limit, len(enabled))
    for source in enabled:
        source_limit = _source_limit(source, per_source_limit)
        try:
            collected.extend(collect_source(source, hours=hours, limit=source_limit))
        except Exception as exc:  # noqa: BLE001
            logging.getLogger(__name__).warning(
                "Source collection failed for %s: %s", source.name, exc
            )
    collected.sort(key=lambda article: article.published_at or "", reverse=True)
    return collected[:limit] if limit is not None else collected


def _per_source_limit(limit: int | None, source_count: int) -> int | None:
    if limit is None or source_count == 0:
        return None
    return max(1, (limit + source_count - 1) // source_count)


def _source_limit(source: SourceConfig, default_limit: int | None) -> int | None:
    if source.max_per_run is None:
        return default_limit
    if default_limit is None:
        return max(0, source.max_per_run)
    return max(0, min(default_limit, source.max_per_run))


def _entry_image(entry: object) -> str | None:
    media_content = getattr(entry, "media_content", None)
    if media_content and isinstance(media_content, list):
        first = media_content[0]
        if isinstance(first, dict) and first.get("url"):
            return str(first["url"])
    links = getattr(entry, "links", None)
    if links and isinstance(links, list):
        for link in links:
            if isinstance(link, dict) and str(link.get("type", "")).startswith("image/"):
                return str(link.get("href") or link.get("url") or "")
    return None
