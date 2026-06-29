"""Apply rule-based classification to existing locally stored articles."""

from __future__ import annotations

import argparse
import json

from sqlalchemy import select

from app.database.models import Article
from app.database.repository import add_article_brands
from app.database.session import init_db, session_scope
from app.processors.rules import rule_based_output


def apply_rules(limit: int | None = None) -> int:
    init_db()
    updated = 0
    with session_scope() as session:
        statement = select(Article).order_by(Article.id.desc())
        if limit:
            statement = statement.limit(limit)
        for article in session.scalars(statement):
            output = rule_based_output(
                article.original_title,
                article.original_summary,
                article.body_text,
            )
            article.category = output.category.value
            article.headline_ko = article.headline_ko or output.headline_ko
            article.summary_ko = article.summary_ko or "\n".join(output.summary_ko)
            article.product_names = json.dumps(output.products, ensure_ascii=False)
            add_article_brands(session, article, output.brands, "mentioned")
            add_article_brands(session, article, output.collaboration_brands, "collaboration")
            updated += 1
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Classify existing articles without AI.")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    count = apply_rules(limit=args.limit)
    print(f"Rule-based classification complete: updated={count}")


if __name__ == "__main__":
    main()
