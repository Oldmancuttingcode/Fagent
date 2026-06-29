"""Datetime parsing and timezone conversion helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo


def utc_now() -> datetime:
    return datetime.now(UTC)


def ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    try:
        return ensure_utc(parsedate_to_datetime(text))
    except (TypeError, ValueError, IndexError):
        pass
    try:
        return ensure_utc(datetime.fromisoformat(text.replace("Z", "+00:00")))
    except ValueError:
        return None


def to_timezone(value: datetime | None, timezone_name: str) -> datetime | None:
    if value is None:
        return None
    return ensure_utc(value).astimezone(ZoneInfo(timezone_name))  # type: ignore[union-attr]


def format_datetime(value: datetime | None, timezone_name: str) -> str:
    converted = to_timezone(value, timezone_name)
    if converted is None:
        return "-"
    return converted.strftime("%Y-%m-%d %H:%M")
