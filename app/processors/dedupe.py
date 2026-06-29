"""Duplicate prevention helpers."""

from __future__ import annotations

from app.utils.text import content_hash, normalize_space, normalize_url


def article_digest(title: str, body_text: str | None, summary: str | None) -> str:
    text = body_text if normalize_space(body_text) else summary
    return content_hash(title, text)


def canonical_url(url: str) -> str:
    return normalize_url(url)
