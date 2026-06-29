from app.processors.dedupe import article_digest, canonical_url


def test_canonical_url_removes_tracking_parameters() -> None:
    url = canonical_url("https://example.com/a?utm_source=x&b=1#section")

    assert url == "https://example.com/a?b=1"


def test_article_digest_uses_normalized_text() -> None:
    first = article_digest(" Title ", "Body   text", None)
    second = article_digest("title", "body text", None)

    assert first == second
