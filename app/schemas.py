"""Shared enums and Pydantic schemas."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ArticleCategory(StrEnum):
    RELEASE = "신상 발매"
    COLLABORATION = "콜라보"
    COLLECTION = "컬렉션"
    BRAND_NEWS = "브랜드 소식"
    DESIGNER_PEOPLE = "디자이너·인사"
    CAMPAIGN = "캠페인"
    POPUP_EVENT = "팝업·이벤트"
    INDUSTRY_BUSINESS = "업계·비즈니스"
    OTHER = "기타"


class UserStateValue(StrEnum):
    NEW = "새 뉴스"
    READ = "읽음"
    SAVED = "저장"
    EXCLUDED = "제외"
    CONTENT_DONE = "콘텐츠 제작 완료"


class TagType(StrEnum):
    ITEM = "items"
    MATERIAL = "materials"
    SILHOUETTE = "silhouettes"
    STYLE = "styles"
    DETAIL = "details"
    COLOR = "colors"
    PATTERN = "patterns"
    CULTURAL_CONTEXT = "cultural_contexts"
    SEASON = "seasons"


class TrendTagsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    silhouettes: list[str] = Field(default_factory=list)
    styles: list[str] = Field(default_factory=list)
    details: list[str] = Field(default_factory=list)
    colors: list[str] = Field(default_factory=list)
    patterns: list[str] = Field(default_factory=list)
    cultural_contexts: list[str] = Field(default_factory=list)
    seasons: list[str] = Field(default_factory=list)


class ArticleAIOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline_ko: str
    summary_ko: list[str] = Field(min_length=1, max_length=3)
    category: ArticleCategory = ArticleCategory.OTHER
    brands: list[str] = Field(default_factory=list)
    collaboration_brands: list[str] = Field(default_factory=list)
    people: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    product_type: str | None = None
    collection_name: str | None = None
    announcement_date: str | None = None
    release_date: str | None = None
    price: str | None = None
    currency: str | None = None
    sales_region: str | None = None
    retailers: list[str] = Field(default_factory=list)
    official_source_url: str | None = None
    is_official: bool = False
    is_rumor: bool = False
    unverified_information: list[str] = Field(default_factory=list)
    trend_tags: TrendTagsOutput = Field(default_factory=TrendTagsOutput)

    @field_validator(
        "brands",
        "collaboration_brands",
        "people",
        "products",
        "retailers",
        "unverified_information",
        mode="after",
    )
    @classmethod
    def dedupe_strings(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for value in values:
            normalized = " ".join(value.strip().split())
            key = normalized.casefold()
            if normalized and key not in seen:
                seen.add(key)
                result.append(normalized)
        return result


class SourceConfig(BaseModel):
    name: str
    type: str
    feed_url: str
    homepage_url: str
    enabled: bool = True
    trust_score: float = 0.5
    max_per_run: int | None = None
    query: str | None = None
    note: str | None = None


class FeedArticle(BaseModel):
    source_name: str
    source_url: str
    title: str
    url: str
    published_at: str | None = None
    summary: str | None = None
    image_url: str | None = None
