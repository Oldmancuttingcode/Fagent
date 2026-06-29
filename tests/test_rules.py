from app.processors.rules import classify_category, extract_known_brands
from app.schemas import ArticleCategory


def test_rule_based_collaboration_category() -> None:
    text = "Supreme x Nike Collection Revealed"

    assert classify_category(text) == ArticleCategory.COLLABORATION


def test_rule_based_release_category() -> None:
    text = "Nike releases a new Air Max sneaker this week"

    assert classify_category(text) == ArticleCategory.RELEASE


def test_seasonal_collection_does_not_default_to_collaboration() -> None:
    text = "Nike presents its FW26 collection with Adidas influences"

    assert classify_category(text) == ArticleCategory.COLLECTION


def test_seasonal_article_with_sale_signal_is_release() -> None:
    text = "Nike FW26 jackets are available now with prices starting at $180"

    assert classify_category(text) == ArticleCategory.RELEASE


def test_domestic_popup_event_category() -> None:
    text = "Nike opens a Seoul pop-up store in Seongsu this weekend"

    assert classify_category(text) == ArticleCategory.POPUP_EVENT


def test_overseas_popup_event_is_not_domestic_popup_event() -> None:
    text = "Nike opens a Paris pop-up store this weekend"

    assert classify_category(text) != ArticleCategory.POPUP_EVENT


def test_fashion_show_is_collection_not_popup_event() -> None:
    text = "Nike hosts a Seoul fashion show for its FW26 collection"

    assert classify_category(text) == ArticleCategory.COLLECTION


def test_extract_known_brands() -> None:
    brands = extract_known_brands("CELINE debuts its first Reebok sneaker")

    assert brands == ["CELINE", "Reebok"]
