"""Weighted trend-signal scoring from collected articles."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlsplit

from app.database.models import Article
from app.processors.trends import extract_trend_terms
from app.utils.dates import ensure_utc, utc_now


@dataclass(frozen=True)
class TrendSignal:
    term: str
    score: float
    mentions: int
    previous_mentions: int
    source_count: int
    source_types: tuple[str, ...]

    @property
    def growth(self) -> int:
        return self.mentions - self.previous_mentions


def build_trend_signals(
    articles: list[Article], window_days: int, limit: int = 12
) -> list[TrendSignal]:
    now = utc_now()
    current_cutoff = now - timedelta(days=window_days)
    previous_cutoff = now - timedelta(days=window_days * 2)
    current = _collect_window(articles, current_cutoff, now)
    previous = _collect_window(articles, previous_cutoff, current_cutoff)

    signals: list[TrendSignal] = []
    for term, mentions in current.mentions.items():
        source_count = len(current.sources[term])
        source_type_count = len(current.source_types[term])
        previous_mentions = previous.mentions.get(term, 0)
        growth = max(0, mentions - previous_mentions)
        score = (
            mentions
            + (source_count - 1) * 1.5
            + (source_type_count - 1) * 1.25
            + growth * 0.75
        )
        signals.append(
            TrendSignal(
                term=term,
                score=round(score, 2),
                mentions=mentions,
                previous_mentions=previous_mentions,
                source_count=source_count,
                source_types=tuple(sorted(current.source_types[term])),
            )
        )
    return sorted(
        signals,
        key=lambda signal: (
            signal.score,
            signal.source_count,
            signal.growth,
            signal.mentions,
        ),
        reverse=True,
    )[:limit]


@dataclass
class _WindowSignals:
    mentions: Counter[str]
    sources: dict[str, set[str]]
    source_types: dict[str, set[str]]


def _collect_window(articles: list[Article], start, end) -> _WindowSignals:
    mentions: Counter[str] = Counter()
    sources: dict[str, set[str]] = defaultdict(set)
    source_types: dict[str, set[str]] = defaultdict(set)
    for article in articles:
        article_date = ensure_utc(article.published_at) or ensure_utc(article.collected_at)
        if article_date is None or not (start <= article_date < end):
            continue
        terms = _article_terms(article)
        source_id = _source_identity(article)
        source_type = article.source.type if article.source else "unknown"
        for term in terms:
            mentions[term] += 1
            sources[term].add(source_id)
            source_types[term].add(source_type)
    return _WindowSignals(mentions=mentions, sources=sources, source_types=source_types)


def _article_terms(article: Article) -> set[str]:
    text = " ".join(
        [
            article.original_title,
            article.headline_ko or "",
            article.original_summary or "",
            article.summary_ko or "",
            article.body_text or "",
        ]
    )
    terms = {
        term
        for group_terms in extract_trend_terms(text).values()
        for term in group_terms
    }
    terms.update(brand.brand.name for brand in article.brands if brand.brand)
    return {term for term in terms if term}


def _source_identity(article: Article) -> str:
    domain = urlsplit(article.original_url).netloc.casefold()
    if domain.startswith("www."):
        domain = domain[4:]
    if domain:
        return domain
    return article.source.name.casefold() if article.source else "unknown"
