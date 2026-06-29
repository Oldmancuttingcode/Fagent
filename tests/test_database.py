from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database.models import Article, Base
from app.database.repository import article_exists, save_article, sync_sources
from app.schemas import SourceConfig
from app.services.ai import fallback_output
from app.utils.dates import utc_now


def test_save_article_and_duplicate_lookup() -> None:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, future=True)

    with session_factory() as session:
        sources = sync_sources(
            session,
            [
                SourceConfig(
                    name="Test",
                    type="media",
                    feed_url="https://example.com/feed",
                    homepage_url="https://example.com",
                )
            ],
        )
        article = save_article(
            session,
            source=sources["Test"],
            original_title="Test title",
            original_url="https://example.com/a",
            content_hash_value="abc",
            published_at=utc_now(),
            image_url=None,
            original_summary="Summary",
            body_text="Body",
            ai_output=fallback_output("테스트", "요약"),
            ai_status="pending",
        )
        session.commit()

        assert article.id is not None
        assert article_exists(session, "https://example.com/a", "different")
        assert article_exists(session, "https://example.com/other", "abc")
        assert session.scalar(select(Article).where(Article.content_hash == "abc")) is not None
