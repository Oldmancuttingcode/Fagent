"""Text normalization helpers."""

from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PREFIXES = ("utm_",)
TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def normalize_space(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def normalize_name(value: str) -> str:
    return normalize_space(value).casefold()


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key not in TRACKING_KEYS and not key.startswith(TRACKING_PREFIXES)
    ]
    cleaned = parts._replace(query=urlencode(query, doseq=True), fragment="")
    return urlunsplit(cleaned)


def content_hash(*parts: str | None) -> str:
    digest = hashlib.sha256()
    for part in parts:
        digest.update(normalize_space(part).casefold().encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()


def truncate(value: str | None, length: int) -> str:
    text = normalize_space(value)
    if len(text) <= length:
        return text
    return text[: length - 1].rstrip() + "…"
