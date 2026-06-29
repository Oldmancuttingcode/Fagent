"""Application settings and YAML configuration helpers."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas import SourceConfig

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
STORAGE_DIR = BASE_DIR / "storage"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    ai_provider: str = Field(default="openai", alias="AI_PROVIDER")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash-lite", alias="GEMINI_MODEL")
    database_url: str = Field(default="sqlite:///storage/fashion_news.db", alias="DATABASE_URL")
    app_timezone: str = Field(default="Asia/Seoul", alias="APP_TIMEZONE")
    default_fetch_hours: int = Field(default=48, alias="DEFAULT_FETCH_HOURS")
    max_articles_per_run: int = Field(default=100, alias="MAX_ARTICLES_PER_RUN")
    use_openai: bool = Field(default=True, alias="USE_OPENAI")

    @property
    def resolved_database_url(self) -> str:
        if self.database_url.startswith("sqlite:///") and not self.database_url.startswith(
            "sqlite:////"
        ):
            db_path = self.database_url.removeprefix("sqlite:///")
            return f"sqlite:///{(BASE_DIR / db_path).as_posix()}"
        return self.database_url

    @property
    def openai_enabled(self) -> bool:
        return (
            self.use_openai
            and self.ai_provider.casefold() == "openai"
            and bool(self.openai_api_key.strip())
        )

    @property
    def gemini_enabled(self) -> bool:
        return self.use_openai and self.ai_provider.casefold() == "gemini" and bool(
            self.gemini_api_key.strip()
        )

    @property
    def ai_enabled(self) -> bool:
        return self.openai_enabled or self.gemini_enabled

    @property
    def active_ai_model(self) -> str:
        if self.gemini_enabled:
            return self.gemini_model
        return self.openai_model


@lru_cache
def get_settings() -> Settings:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    (STORAGE_DIR / "logs").mkdir(parents=True, exist_ok=True)
    return Settings()


def _read_yaml(path: Path) -> Any:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_sources(path: Path | None = None) -> list[SourceConfig]:
    raw_sources = _read_yaml(path or CONFIG_DIR / "sources.yaml") or []
    return [SourceConfig.model_validate(item) for item in raw_sources]


def load_watchlist(path: Path | None = None) -> list[str]:
    raw = _read_yaml(path or CONFIG_DIR / "watchlist.yaml") or {}
    brands = raw.get("brands", []) if isinstance(raw, dict) else []
    return [str(brand).strip() for brand in brands if str(brand).strip()]


def save_watchlist(brands: list[str], path: Path | None = None) -> None:
    target = path or CONFIG_DIR / "watchlist.yaml"
    normalized = sorted({" ".join(brand.strip().split()) for brand in brands if brand.strip()})
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as file:
        yaml.safe_dump({"brands": normalized}, file, allow_unicode=True, sort_keys=False)
