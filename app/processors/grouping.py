"""Heuristic event-level news grouping."""

from __future__ import annotations

from datetime import timedelta

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import Article, ArticleBrand, NewsGroup, NewsGroupArticle
from app.database.repository import add_article_to_group, create_group_for_article
from app.utils.dates import ensure_utc
from app.utils.text import normalize_space


def assign_group(session: Session, article: Article) -> NewsGroup:
    match = find_matching_group(session, article)
    if match is None:
        return create_group_for_article(session, article)
    add_article_to_group(session, match, article)
    return match


def find_matching_group(session: Session, article: Article) -> NewsGroup | None:
    groups = list(
        session.scalars(
            select(NewsGroup)
            .options(
                selectinload(NewsGroup.articles)
                .selectinload(NewsGroupArticle.article)
                .selectinload(Article.brands)
                .selectinload(ArticleBrand.brand)
            )
            .order_by(NewsGroup.last_updated_at.desc())
            .limit(200)
        )
    )
    best_group: NewsGroup | None = None
    best_score = 0
    for group in groups:
        score = group_match_score(group, article)
        if score > best_score:
            best_score = score
            best_group = group
    return best_group if best_score >= 60 else None


def group_match_score(group: NewsGroup, article: Article) -> int:
    title = normalize_space(article.headline_ko or article.original_title)
    title_score = fuzz.token_set_ratio(group.representative_title, title)
    brand_score = _brand_overlap_score(group, article)
    date_score = _date_score(group, article)
    official_score = (
        15
        if article.official_source_url and article.official_source_url == group.official_source_url
        else 0
    )
    product_score = 10 if _product_hint(group.representative_title, article) else 0
    score = title_score * 0.58 + brand_score + date_score + official_score + product_score
    return min(100, int(score))


def _brand_overlap_score(group: NewsGroup, article: Article) -> int:
    group_brands: set[str] = set()
    for relation in group.articles:
        group_brands.update(
            brand.brand.normalized_name for brand in relation.article.brands if brand.brand
        )
    article_brands = {brand.brand.normalized_name for brand in article.brands if brand.brand}
    if not group_brands or not article_brands:
        return 0
    overlap = group_brands & article_brands
    if len(overlap) >= 2:
        return 25
    return 15 if overlap else -10


def _date_score(group: NewsGroup, article: Article) -> int:
    if not group.first_published_at or not article.published_at:
        return 4
    group_date = ensure_utc(group.first_published_at)
    article_date = ensure_utc(article.published_at)
    if not group_date or not article_date:
        return 0
    delta = abs(group_date - article_date)
    if delta <= timedelta(days=3):
        return 12
    if delta <= timedelta(days=10):
        return 5
    return -10


def _product_hint(title: str, article: Article) -> bool:
    hints = [article.collection_name or "", article.product_names or ""]
    lowered = title.casefold()
    return any(hint and hint.casefold() in lowered for hint in hints)
