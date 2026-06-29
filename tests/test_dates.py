from datetime import UTC

from app.utils.dates import parse_datetime


def test_parse_rss_datetime_as_utc() -> None:
    parsed = parse_datetime("Mon, 01 Jan 2024 12:30:00 GMT")

    assert parsed is not None
    assert parsed.tzinfo == UTC
    assert parsed.hour == 12
