"""Pipeline orchestration."""

from __future__ import annotations

from dataclasses import dataclass

from app.collectors.rss import collect_sources
from app.config import get_settings, load_sources
from app.database.repository import (
    article_exists,
    get_ai_cache,
    log_processing,
    save_ai_cache,
    save_article,
    sync_sources,
)
from app.database.session import init_db, session_scope
from app.extractors.article import extract_article
from app.processors.dedupe import article_digest, canonical_url
from app.processors.grouping import assign_group
from app.processors.rules import rule_based_output
from app.services.ai import ArticleAIService
from app.utils.dates import parse_datetime
from app.utils.logging import configure_logging


@dataclass(frozen=True)
class PipelineResult:
    collected: int
    saved: int
    skipped: int
    failed: int


def run_pipeline(hours: int | None = None, limit: int | None = None) -> PipelineResult:
    settings = get_settings()
    logger = configure_logging()
    init_db()
    source_configs = load_sources()
    hours_value = hours or settings.default_fetch_hours
    limit_value = limit or settings.max_articles_per_run
    feed_articles = collect_sources(source_configs, hours=hours_value, limit=limit_value)
    ai_service = ArticleAIService(settings)

    saved = 0
    skipped = 0
    failed = 0
    with session_scope() as session:
        sources_by_name = sync_sources(session, source_configs)
        for feed_article in feed_articles:
            url = canonical_url(feed_article.url)
            try:
                try:
                    extracted = extract_article(url, feed_article.image_url)
                    body_text = extracted.body_text
                    image_url = extracted.image_url or feed_article.image_url
                except Exception as exc:  # noqa: BLE001
                    body_text = None
                    image_url = feed_article.image_url
                    log_processing(session, "extract", f"Extraction failed: {exc}", "WARNING", url)

                digest = article_digest(feed_article.title, body_text, feed_article.summary)
                if article_exists(session, url, digest):
                    skipped += 1
                    continue

                ai_output = get_ai_cache(session, digest)
                ai_status = "cached" if ai_output else "pending"
                if ai_output is None and ai_service.enabled:
                    try:
                        ai_output = ai_service.analyze(
                            feed_article.title,
                            url,
                            feed_article.source_name,
                            body_text or feed_article.summary,
                        )
                        save_ai_cache(session, digest, settings.active_ai_model, ai_output)
                        ai_status = "done"
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("AI analysis failed for %s: %s", url, exc)
                        log_processing(session, "ai", f"AI analysis failed: {exc}", "WARNING", url)
                if ai_output is None:
                    ai_output = rule_based_output(
                        feed_article.title,
                        feed_article.summary,
                        body_text,
                    )

                source = sources_by_name[feed_article.source_name]
                article = save_article(
                    session,
                    source=source,
                    original_title=feed_article.title,
                    original_url=url,
                    content_hash_value=digest,
                    published_at=parse_datetime(feed_article.published_at),
                    image_url=image_url,
                    original_summary=feed_article.summary,
                    body_text=body_text,
                    ai_output=ai_output,
                    ai_status=ai_status,
                )
                assign_group(session, article)
                saved += 1
            except Exception as exc:  # noqa: BLE001
                failed += 1
                logger.exception("Article processing failed for %s", url)
                log_processing(session, "article", f"Article failed: {exc}", "ERROR", url)
    return PipelineResult(collected=len(feed_articles), saved=saved, skipped=skipped, failed=failed)
