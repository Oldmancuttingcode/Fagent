from app.collectors.rss import collect_sources
from app.schemas import FeedArticle, SourceConfig


def _source(name: str) -> SourceConfig:
    return SourceConfig(
        name=name,
        type="media",
        feed_url=f"https://{name}.example/feed",
        homepage_url=f"https://{name}.example",
    )


def test_collect_sources_respects_source_max_per_run(monkeypatch) -> None:
    requested_limits = []
    sneaker_source = _source("sneaker")
    sneaker_source.max_per_run = 1
    general_source = _source("general")

    def fake_collect_source(source, hours, limit):
        requested_limits.append((source.name, limit))
        return [
            FeedArticle(
                source_name=source.name,
                source_url=source.homepage_url,
                title=f"{source.name} story {index}",
                url=f"https://{source.name}.example/story-{index}",
                published_at="2026-06-29T00:00:00+00:00",
            )
            for index in range(limit or 0)
        ]

    monkeypatch.setattr("app.collectors.rss.collect_source", fake_collect_source)

    articles = collect_sources([sneaker_source, general_source], hours=24, limit=6)

    assert len(articles) == 4
    assert requested_limits == [("sneaker", 1), ("general", 3)]


def test_collect_sources_shares_limit_across_enabled_sources(monkeypatch) -> None:
    requested_limits = []

    def fake_collect_source(source, hours, limit):
        requested_limits.append((source.name, limit))
        return [
            FeedArticle(
                source_name=source.name,
                source_url=source.homepage_url,
                title=f"{source.name} story",
                url=f"https://{source.name}.example/story",
                published_at="2026-06-29T00:00:00+00:00",
            )
        ]

    monkeypatch.setattr("app.collectors.rss.collect_source", fake_collect_source)

    articles = collect_sources([_source("a"), _source("b"), _source("c")], hours=24, limit=5)

    assert len(articles) == 3
    assert requested_limits == [("a", 2), ("b", 2), ("c", 2)]
