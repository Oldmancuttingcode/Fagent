from app.schemas import ArticleAIOutput, ArticleCategory


def test_ai_output_validates_and_dedupes_lists() -> None:
    output = ArticleAIOutput.model_validate(
        {
            "headline_ko": "슈프림과 나이키 협업 공개",
            "summary_ko": ["슈프림과 나이키가 새 협업을 공개했다."],
            "category": "콜라보",
            "brands": ["Nike", "nike", " Supreme "],
            "collaboration_brands": ["Nike", "Supreme"],
            "people": [],
            "products": [],
            "trend_tags": {"items": ["스니커즈"]},
        }
    )

    assert output.category == ArticleCategory.COLLABORATION
    assert output.brands == ["Nike", "Supreme"]
    assert output.trend_tags.items == ["스니커즈"]
