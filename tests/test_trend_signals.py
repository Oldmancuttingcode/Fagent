from datetime import timedelta
from types import SimpleNamespace

from app.processors.trend_signals import build_trend_signals
from app.utils.dates import utc_now


def _article(title: str, source_name: str, source_type: str, url: str, days_ago: int = 1):
    return SimpleNamespace(
        original_title=title,
        headline_ko=None,
        original_summary="",
        summary_ko=None,
        body_text="",
        published_at=utc_now() - timedelta(days=days_ago),
        collected_at=utc_now() - timedelta(days=days_ago),
        original_url=url,
        source=SimpleNamespace(name=source_name, type=source_type),
        brands=[],
    )


def test_build_trend_signals_rewards_source_diversity() -> None:
    articles = [
        _article("Black leather sneaker release", "A", "media", "https://a.example/story"),
        _article("Black leather sneaker trend", "B", "trade", "https://b.example/story"),
        _article("Black leather sneaker archive", "C", "gdelt", "https://c.example/story"),
        _article("Black sneaker previous", "A", "media", "https://a.example/old", days_ago=10),
    ]

    signals = build_trend_signals(articles, window_days=7)
    sneaker = next(signal for signal in signals if signal.term == "sneaker")

    assert sneaker.mentions == 3
    assert sneaker.previous_mentions == 1
    assert sneaker.source_count == 3
    assert sneaker.growth == 2
    assert sneaker.source_types == ("gdelt", "media", "trade")
