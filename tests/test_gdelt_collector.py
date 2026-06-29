from app.collectors.gdelt import collect_gdelt_source
from app.schemas import SourceConfig


class DummyResponse:
    status_code = 200

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {
            "articles": [
                {
                    "title": "Suede sneakers are gaining momentum",
                    "url": "https://example.com/story?utm_source=x",
                    "seendate": "20260629T120000Z",
                    "sourceCommonName": "Example",
                    "language": "English",
                    "sourceCountry": "United States",
                    "socialimage": "https://example.com/image.jpg",
                }
            ]
        }


def test_collect_gdelt_source_maps_articles(monkeypatch, tmp_path) -> None:
    calls = {}
    monkeypatch.setattr("app.collectors.gdelt.BACKOFF_PATH", tmp_path / "backoff.json")

    def fake_get(url, params, timeout):
        calls["url"] = url
        calls["params"] = params
        calls["timeout"] = timeout
        return DummyResponse()

    monkeypatch.setattr("app.collectors.gdelt.httpx.get", fake_get)
    source = SourceConfig(
        name="GDELT Fashion Signal",
        type="gdelt",
        feed_url="https://api.gdeltproject.org/api/v2/doc/doc",
        homepage_url="https://www.gdeltproject.org",
        query="fashion",
    )

    articles = collect_gdelt_source(source, hours=48, limit=10)

    assert calls["params"]["query"] == "fashion"
    assert calls["params"]["timespan"] == "2d"
    assert articles[0].title == "Suede sneakers are gaining momentum"
    assert articles[0].url == "https://example.com/story"
    assert articles[0].source_name == "GDELT Fashion Signal"
    assert "Example" in articles[0].summary


def test_collect_gdelt_source_skips_during_backoff(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.collectors.gdelt.BACKOFF_PATH", tmp_path / "backoff.json")
    (tmp_path / "backoff.json").write_text(
        '{"retry_after": "2999-01-01T00:00:00+00:00"}',
        encoding="utf-8",
    )

    def fail_get(*args, **kwargs):
        raise AssertionError("GDELT should not be called during backoff")

    monkeypatch.setattr("app.collectors.gdelt.httpx.get", fail_get)
    source = SourceConfig(
        name="GDELT Fashion Signal",
        type="gdelt",
        feed_url="https://api.gdeltproject.org/api/v2/doc/doc",
        homepage_url="https://www.gdeltproject.org",
    )

    assert collect_gdelt_source(source, hours=24, limit=10) == []
