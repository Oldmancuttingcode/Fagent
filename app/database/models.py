"""SQLAlchemy ORM models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.schemas import ArticleCategory, UserStateValue
from app.utils.dates import utc_now


class Base(DeclarativeBase):
    pass


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    type: Mapped[str] = mapped_column(String(50), default="media")
    feed_url: Mapped[str] = mapped_column(Text)
    homepage_url: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    trust_score: Mapped[float] = mapped_column(Float, default=0.5)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    articles: Mapped[list[Article]] = relationship(back_populates="source")


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), index=True)
    original_title: Mapped[str] = mapped_column(Text)
    headline_ko: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_url: Mapped[str] = mapped_column(Text, unique=True)
    official_source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    announcement_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    release_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    body_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_ko: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(50), default=ArticleCategory.OTHER.value)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    product_names: Mapped[str | None] = mapped_column(Text, nullable=True)
    product_type: Mapped[str | None] = mapped_column(String(200), nullable=True)
    collection_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    price: Mapped[str | None] = mapped_column(String(100), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(30), nullable=True)
    sales_region: Mapped[str | None] = mapped_column(String(200), nullable=True)
    retailers: Mapped[str | None] = mapped_column(Text, nullable=True)
    people: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_official: Mapped[bool] = mapped_column(Boolean, default=False)
    is_rumor: Mapped[bool] = mapped_column(Boolean, default=False)
    unverified_information: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_status: Mapped[str] = mapped_column(String(50), default="pending")

    source: Mapped[Source] = relationship(back_populates="articles")
    brands: Mapped[list[ArticleBrand]] = relationship(
        back_populates="article", cascade="all, delete-orphan"
    )
    trend_tags: Mapped[list[ArticleTrendTag]] = relationship(
        back_populates="article", cascade="all, delete-orphan"
    )
    user_state: Mapped[UserState | None] = relationship(
        back_populates="article", cascade="all, delete-orphan", uselist=False
    )


class NewsGroup(Base):
    __tablename__ = "news_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    representative_title: Mapped[str] = mapped_column(Text)
    representative_article_id: Mapped[int | None] = mapped_column(
        ForeignKey("articles.id"), nullable=True
    )
    first_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    official_source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    article_count: Mapped[int] = mapped_column(Integer, default=0)

    articles: Mapped[list[NewsGroupArticle]] = relationship(
        back_populates="group", cascade="all, delete-orphan"
    )


class NewsGroupArticle(Base):
    __tablename__ = "news_group_articles"
    __table_args__ = (UniqueConstraint("group_id", "article_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("news_groups.id"), index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id"), index=True)

    group: Mapped[NewsGroup] = relationship(back_populates="articles")
    article: Mapped[Article] = relationship()


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    normalized_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)


class ArticleBrand(Base):
    __tablename__ = "article_brands"
    __table_args__ = (UniqueConstraint("article_id", "brand_id", "role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id"), index=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"), index=True)
    role: Mapped[str] = mapped_column(String(50), default="mentioned")

    article: Mapped[Article] = relationship(back_populates="brands")
    brand: Mapped[Brand] = relationship()


class TrendTag(Base):
    __tablename__ = "trend_tags"
    __table_args__ = (UniqueConstraint("tag_type", "normalized_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tag_type: Mapped[str] = mapped_column(String(50), index=True)
    name: Mapped[str] = mapped_column(String(200))
    normalized_name: Mapped[str] = mapped_column(String(200), index=True)


class ArticleTrendTag(Base):
    __tablename__ = "article_trend_tags"
    __table_args__ = (UniqueConstraint("article_id", "tag_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id"), index=True)
    tag_id: Mapped[int] = mapped_column(ForeignKey("trend_tags.id"), index=True)

    article: Mapped[Article] = relationship(back_populates="trend_tags")
    tag: Mapped[TrendTag] = relationship()


class UserState(Base):
    __tablename__ = "user_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id"), unique=True)
    state: Mapped[str] = mapped_column(String(50), default=UserStateValue.NEW.value)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    article: Mapped[Article] = relationship(back_populates="user_state")


class ProcessingLog(Base):
    __tablename__ = "processing_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    level: Mapped[str] = mapped_column(String(20), default="INFO")
    stage: Mapped[str] = mapped_column(String(80))
    message: Mapped[str] = mapped_column(Text)
    article_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AICache(Base):
    __tablename__ = "ai_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    response_json: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
