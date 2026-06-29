from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Base
from app.database.repository import save_article, sync_sources
from app.processors.grouping import assign_group
from app.schemas import ArticleAIOutput, SourceConfig
from app.utils.dates import utc_now


def _output(title: str) -> ArticleAIOutput:
    return ArticleAIOutput(
        headline_ko=title,
        summary_ko=["요약"],
        category="콜라보",
        brands=["Supreme", "Nike"],
        collaboration_brands=["Supreme", "Nike"],
        people=[],
        products=[],
        trend_tags={},
    )


def test_similar_articles_share_group() -> None:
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
        first = save_article(
            session,
            source=sources["Test"],
            original_title="Supreme Announces New Nike Collaboration",
            original_url="https://example.com/a",
            content_hash_value="hash-a",
            published_at=utc_now(),
            image_url=None,
            original_summary=None,
            body_text="Body",
            ai_output=_output("Supreme Announces New Nike Collaboration"),
            ai_status="done",
        )
        group = assign_group(session, first)
        second = save_article(
            session,
            source=sources["Test"],
            original_title="Supreme x Nike Collection Revealed",
            original_url="https://example.com/b",
            content_hash_value="hash-b",
            published_at=utc_now() + timedelta(hours=1),
            image_url=None,
            original_summary=None,
            body_text="Body",
            ai_output=_output("Supreme x Nike Collection Revealed"),
            ai_status="done",
        )
        second_group = assign_group(session, second)

        assert second_group.id == group.id
        assert second_group.article_count == 2
