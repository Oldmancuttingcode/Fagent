"""Persistence operations for sources, articles, groups, and user state."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import (
    AICache,
    Article,
    ArticleBrand,
    ArticleTrendTag,
    Brand,
    NewsGroup,
    NewsGroupArticle,
    ProcessingLog,
    Source,
    TrendTag,
    UserState,
)
from app.schemas import ArticleAIOutput, SourceConfig, TagType, UserStateValue
from app.utils.dates import ensure_utc, utc_now
from app.utils.text import normalize_name


def sync_sources(session: Session, source_configs: list[SourceConfig]) -> dict[str, Source]:
    result: dict[str, Source] = {}
    for config in source_configs:
        source = session.scalar(select(Source).where(Source.name == config.name))
        if source is None:
            source = Source(name=config.name)
            session.add(source)
        source.type = config.type
        source.feed_url = config.feed_url
        source.homepage_url = config.homepage_url
        source.enabled = config.enabled
        source.trust_score = config.trust_score
        result[source.name] = source
    session.flush()
    return result


def article_exists(session: Session, url: str, digest: str) -> bool:
    statement = select(Article.id).where(
        (Article.original_url == url) | (Article.content_hash == digest)
    )
    return session.scalar(statement) is not None


def get_ai_cache(session: Session, digest: str) -> ArticleAIOutput | None:
    cache = session.scalar(select(AICache).where(AICache.content_hash == digest))
    if cache is None:
        return None
    return ArticleAIOutput.model_validate_json(cache.response_json)


def save_ai_cache(session: Session, digest: str, model: str, output: ArticleAIOutput) -> None:
    cache = session.scalar(select(AICache).where(AICache.content_hash == digest))
    if cache is None:
        cache = AICache(content_hash=digest, model=model, response_json="")
        session.add(cache)
    cache.model = model
    cache.response_json = output.model_dump_json()


def save_article(
    session: Session,
    *,
    source: Source,
    original_title: str,
    original_url: str,
    content_hash_value: str,
    published_at: datetime | None,
    image_url: str | None,
    original_summary: str | None,
    body_text: str | None,
    ai_output: ArticleAIOutput | None,
    ai_status: str,
) -> Article:
    article = Article(
        source_id=source.id,
        original_title=original_title,
        headline_ko=ai_output.headline_ko if ai_output else original_title,
        original_url=original_url,
        official_source_url=ai_output.official_source_url if ai_output else None,
        published_at=ensure_utc(published_at),
        collected_at=utc_now(),
        announcement_date=ai_output.announcement_date if ai_output else None,
        release_date=ai_output.release_date if ai_output else None,
        image_url=image_url,
        original_summary=original_summary,
        body_text=body_text,
        summary_ko="\n".join(ai_output.summary_ko) if ai_output else original_summary,
        category=ai_output.category.value if ai_output else "기타",
        content_hash=content_hash_value,
        product_names=json.dumps(ai_output.products, ensure_ascii=False) if ai_output else None,
        product_type=ai_output.product_type if ai_output else None,
        collection_name=ai_output.collection_name if ai_output else None,
        price=ai_output.price if ai_output else None,
        currency=ai_output.currency if ai_output else None,
        sales_region=ai_output.sales_region if ai_output else None,
        retailers=json.dumps(ai_output.retailers, ensure_ascii=False) if ai_output else None,
        people=json.dumps(ai_output.people, ensure_ascii=False) if ai_output else None,
        is_official=ai_output.is_official if ai_output else False,
        is_rumor=ai_output.is_rumor if ai_output else False,
        unverified_information=(
            json.dumps(ai_output.unverified_information, ensure_ascii=False) if ai_output else None
        ),
        ai_status=ai_status,
    )
    session.add(article)
    session.flush()
    session.add(UserState(article_id=article.id, state=UserStateValue.NEW.value))

    if ai_output:
        add_article_brands(session, article, ai_output.brands, "mentioned")
        add_article_brands(session, article, ai_output.collaboration_brands, "collaboration")
        add_trend_tags(session, article, ai_output)
    return article


def add_article_brands(
    session: Session, article: Article, brand_names: list[str], role: str
) -> None:
    for name in brand_names:
        normalized = normalize_name(name)
        if not normalized:
            continue
        brand = session.scalar(select(Brand).where(Brand.normalized_name == normalized))
        if brand is None:
            brand = Brand(name=name.strip(), normalized_name=normalized)
            session.add(brand)
            session.flush()
        exists = session.scalar(
            select(ArticleBrand.id).where(
                ArticleBrand.article_id == article.id,
                ArticleBrand.brand_id == brand.id,
                ArticleBrand.role == role,
            )
        )
        if exists is None:
            session.add(ArticleBrand(article_id=article.id, brand_id=brand.id, role=role))


def add_trend_tags(session: Session, article: Article, output: ArticleAIOutput) -> None:
    tag_map = {
        TagType.ITEM: output.trend_tags.items,
        TagType.MATERIAL: output.trend_tags.materials,
        TagType.SILHOUETTE: output.trend_tags.silhouettes,
        TagType.STYLE: output.trend_tags.styles,
        TagType.DETAIL: output.trend_tags.details,
        TagType.COLOR: output.trend_tags.colors,
        TagType.PATTERN: output.trend_tags.patterns,
        TagType.CULTURAL_CONTEXT: output.trend_tags.cultural_contexts,
        TagType.SEASON: output.trend_tags.seasons,
    }
    for tag_type, names in tag_map.items():
        for name in names:
            normalized = normalize_name(name)
            if not normalized:
                continue
            tag = session.scalar(
                select(TrendTag).where(
                    TrendTag.tag_type == tag_type.value,
                    TrendTag.normalized_name == normalized,
                )
            )
            if tag is None:
                tag = TrendTag(
                    tag_type=tag_type.value,
                    name=name.strip(),
                    normalized_name=normalized,
                )
                session.add(tag)
                session.flush()
            exists = session.scalar(
                select(ArticleTrendTag.id).where(
                    ArticleTrendTag.article_id == article.id,
                    ArticleTrendTag.tag_id == tag.id,
                )
            )
            if exists is None:
                session.add(ArticleTrendTag(article_id=article.id, tag_id=tag.id))


def log_processing(
    session: Session, stage: str, message: str, level: str = "INFO", article_url: str | None = None
) -> None:
    session.add(ProcessingLog(stage=stage, message=message, level=level, article_url=article_url))


def set_user_state(session: Session, article_id: int, state: UserStateValue) -> None:
    user_state = session.scalar(select(UserState).where(UserState.article_id == article_id))
    if user_state is None:
        user_state = UserState(article_id=article_id)
        session.add(user_state)
    user_state.state = state.value
    user_state.updated_at = utc_now()


def get_articles(session: Session) -> list[Article]:
    statement = (
        select(Article)
        .options(
            selectinload(Article.source),
            selectinload(Article.brands).selectinload(ArticleBrand.brand),
            selectinload(Article.user_state),
        )
        .order_by(Article.published_at.desc().nullslast(), Article.collected_at.desc())
    )
    return list(session.scalars(statement))


def create_group_for_article(session: Session, article: Article) -> NewsGroup:
    group = NewsGroup(
        representative_title=article.headline_ko or article.original_title,
        representative_article_id=article.id,
        first_published_at=article.published_at,
        last_updated_at=utc_now(),
        official_source_url=article.official_source_url,
        article_count=1,
    )
    session.add(group)
    session.flush()
    session.add(NewsGroupArticle(group_id=group.id, article_id=article.id))
    return group


def add_article_to_group(session: Session, group: NewsGroup, article: Article) -> None:
    exists = session.scalar(
        select(NewsGroupArticle.id).where(
            NewsGroupArticle.group_id == group.id,
            NewsGroupArticle.article_id == article.id,
        )
    )
    if exists is None:
        session.add(NewsGroupArticle(group_id=group.id, article_id=article.id))
        group.article_count += 1
        group.last_updated_at = utc_now()
    if article.official_source_url and not group.official_source_url:
        group.official_source_url = article.official_source_url
    if article.published_at and (
        group.first_published_at is None or article.published_at < group.first_published_at
    ):
        group.first_published_at = article.published_at
