from app.processors.trends import extract_trend_terms


def test_extract_trend_terms_groups_keywords() -> None:
    terms = extract_trend_terms(
        "Nike releases a black leather sneaker for Fall/Winter with outdoor styling"
    )

    assert "sneaker" in terms["아이템"]
    assert "leather" in terms["소재"]
    assert "black" in terms["컬러"]
    assert "outdoor" in terms["스타일"]
    assert "fall/winter" in terms["시즌"]
