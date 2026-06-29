"""Article body extraction from public web pages."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
import trafilatura
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from app.utils.text import normalize_space


@dataclass(frozen=True)
class ExtractedArticle:
    body_text: str | None
    image_url: str | None


@retry(wait=wait_exponential(multiplier=0.5, min=0.5, max=4), stop=stop_after_attempt(3))
def fetch_html(url: str, timeout: float = 12.0) -> str:
    headers = {"User-Agent": "FashionRadarMVP/0.1 (+local personal news dashboard)"}
    with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
        response = client.get(url)
        response.raise_for_status()
        return response.text


def extract_article(url: str, fallback_image_url: str | None = None) -> ExtractedArticle:
    html = fetch_html(url)
    body = trafilatura.extract(html, include_comments=False, include_tables=False)
    image = _extract_image(html) or fallback_image_url
    return ExtractedArticle(body_text=normalize_space(body), image_url=image)


def _extract_image(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    for selector in [
        ("meta", {"property": "og:image"}),
        ("meta", {"name": "twitter:image"}),
    ]:
        tag = soup.find(*selector)
        if tag and tag.get("content"):
            return str(tag["content"])
    image = soup.find("img")
    if image and image.get("src"):
        return str(image["src"])
    return None
