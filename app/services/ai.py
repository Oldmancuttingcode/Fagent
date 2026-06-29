"""Structured AI extraction service."""

from __future__ import annotations

import json
import re

import httpx
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import Settings
from app.processors.rules import rule_based_output
from app.schemas import ArticleAIOutput
from app.utils.text import truncate

SYSTEM_PROMPT = """
You classify public fashion news articles for a Korean personal dashboard.
Use only facts present in the article. Do not guess missing release dates, prices, retailers,
official source URLs, or product details. Return concise Korean summaries focused on facts.
"""


class AIUnavailableError(RuntimeError):
    """Raised when AI extraction is disabled or unavailable."""


class ArticleAIService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.openai_client = (
            OpenAI(api_key=settings.openai_api_key) if settings.openai_enabled else None
        )

    @property
    def enabled(self) -> bool:
        return self.openai_client is not None or self.settings.gemini_enabled

    @retry(wait=wait_exponential(multiplier=1, min=1, max=8), stop=stop_after_attempt(3))
    def analyze(self, title: str, url: str, source: str, body_text: str | None) -> ArticleAIOutput:
        if self.openai_client is not None:
            return self._analyze_openai(title, url, source, body_text)
        if self.settings.gemini_enabled:
            return self._analyze_gemini(title, url, source, body_text)
        raise AIUnavailableError("AI extraction is disabled or no provider API key is configured.")

    def _analyze_openai(
        self, title: str, url: str, source: str, body_text: str | None
    ) -> ArticleAIOutput:
        user_prompt = f"""
Title: {title}
URL: {url}
Source: {source}

Article text:
{truncate(body_text, 12000)}
"""
        completion = self.openai_client.beta.chat.completions.parse(
            model=self.settings.openai_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            response_format=ArticleAIOutput,
            timeout=30,
        )
        parsed = completion.choices[0].message.parsed
        if parsed is None:
            raise AIUnavailableError("OpenAI returned no structured output.")
        return parsed

    def _analyze_gemini(
        self, title: str, url: str, source: str, body_text: str | None
    ) -> ArticleAIOutput:
        endpoint = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        prompt = f"""
{SYSTEM_PROMPT}

Return only JSON that matches this shape:
{{
  "headline_ko": "한국어 제목",
  "summary_ko": ["핵심 사실 1", "핵심 사실 2", "핵심 사실 3"],
  "category": "기타",
  "brands": [],
  "collaboration_brands": [],
  "people": [],
  "products": [],
  "product_type": null,
  "collection_name": null,
  "announcement_date": null,
  "release_date": null,
  "price": null,
  "currency": null,
  "sales_region": null,
  "retailers": [],
  "official_source_url": null,
  "is_official": false,
  "is_rumor": false,
  "unverified_information": [],
  "trend_tags": {{
    "items": [],
    "materials": [],
    "silhouettes": [],
    "styles": [],
    "details": [],
    "colors": [],
    "patterns": [],
    "cultural_contexts": [],
    "seasons": []
  }}
}}

Allowed category values:
신상 발매, 콜라보, 컬렉션, 브랜드 소식, 디자이너·인사, 캠페인, 팝업·이벤트, 업계·비즈니스, 기타

Title: {title}
URL: {url}
Source: {source}

Article text:
{truncate(body_text, 12000)}
"""
        response = httpx.post(
            endpoint,
            params={"key": self.settings.gemini_api_key},
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.2,
                    "responseMimeType": "application/json",
                },
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        try:
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIUnavailableError("Gemini returned no structured text.") from exc
        return ArticleAIOutput.model_validate(_parse_json_text(text))


def _parse_json_text(text: str) -> dict:
    cleaned = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL)
    if fenced:
        cleaned = fenced.group(1).strip()
    return json.loads(cleaned)


def fallback_output(title: str, summary: str | None) -> ArticleAIOutput:
    return rule_based_output(title, summary)
