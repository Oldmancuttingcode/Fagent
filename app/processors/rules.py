"""Rule-based article enrichment used when external AI is disabled."""

from __future__ import annotations

import re

from app.schemas import ArticleAIOutput, ArticleCategory
from app.utils.text import normalize_space, truncate

COLLABORATION_PATTERNS = [
    r"\s+x\s+",
    r"\s+×\s+",
    r"\bcollab(?:oration)?\b",
    r"\bcapsule\s+collab(?:oration)?\b",
    r"\bteams?\s+up\b",
    r"\bpartners?\s+with\b",
    r"\bjoint\b",
    r"협업",
    r"콜라보",
]

RELEASE_PATTERNS = [
    r"\brelease(?:s|d)?\b",
    r"\bdrop(?:s|ped)?\b",
    r"\blaunch(?:es|ed)?\b",
    r"\bavailable\b",
    r"\bpre-?order\b",
    r"\bdebut(?:s|ed)?\b",
    r"\bnew\b",
    r"발매",
    r"출시",
    r"공개",
]

STRONG_RELEASE_PATTERNS = [
    r"\brelease\s+date\b",
    r"\bset\s+to\s+release\b",
    r"\bavailable\s+(?:now|on|from)\b",
    r"\bgo(?:es)?\s+on\s+sale\b",
    r"\bdrop(?:s|ped|ping)?\s+(?:on|this|next|tomorrow|today)\b",
    r"\bpre-?order\b",
    r"\bprice(?:d)?\s+at\b",
    r"발매일",
    r"출시일",
    r"판매",
    r"구매",
]

COLLECTION_PATTERNS = [
    r"\bcollection\b",
    r"\blookbook\b",
    r"\brunway\b",
    r"\bfashion\s+show\b",
    r"\bfashion\s+week\b",
    r"\bshowcases?\b",
    r"컬렉션",
    r"패션쇼",
    r"런웨이",
]

SEASONAL_COLLECTION_PATTERNS = [
    r"\bss\d{2}\b",
    r"\bfw\d{2}\b",
    r"\b(?:ss|fw)\s*\d{2}\b",
    r"\bspring\s*/\s*summer\b",
    r"\bfall\s*/\s*winter\b",
    r"\bspring summer\b",
    r"\bfall winter\b",
    r"\bautumn winter\b",
    r"\bresort\s+\d{4}\b",
    r"\bpre-fall\s+\d{4}\b",
]

POPUP_EVENT_PATTERNS = [
    r"\bpop-?up\b",
    r"\bpop-?up\s+store\b",
    r"\bactivation\b",
    r"\bexhibition\b",
    r"\bevent\b",
    r"\bflagship\s+event\b",
    r"팝업",
    r"팝업스토어",
    r"이벤트",
    r"전시",
]

KOREA_EVENT_PATTERNS = [
    r"\bkorea\b",
    r"\bkorean\b",
    r"\bseoul\b",
    r"\bgangnam\b",
    r"\bseongsu\b",
    r"\bhannam\b",
    r"\bhongdae\b",
    r"\bapgujeong\b",
    r"\bbusan\b",
    r"\bdaegu\b",
    r"한국",
    r"국내",
    r"서울",
    r"성수",
    r"한남",
    r"강남",
    r"홍대",
    r"압구정",
    r"부산",
    r"대구",
]

KNOWN_BRANDS = [
    "A Ma Maniére",
    "Adidas",
    "ASICS",
    "Balenciaga",
    "Birkenstock",
    "CELINE",
    "Comme des Garçons",
    "Converse",
    "Dior",
    "Gucci",
    "KENZO",
    "Louis Vuitton",
    "Moschino",
    "New Balance",
    "Nike",
    "Paraboot",
    "Puma",
    "Rabanne",
    "Reebok",
    "Sacai",
    "Stüssy",
    "Supreme",
    "The North Face",
    "UNIQLO",
    "Vans",
]


def rule_based_output(
    title: str,
    summary: str | None,
    body_text: str | None = None,
) -> ArticleAIOutput:
    text = normalize_space(" ".join([title, summary or "", body_text or ""]))
    category = classify_category(text)
    brands = extract_known_brands(text)
    collaboration_brands = brands if category == ArticleCategory.COLLABORATION else []
    return ArticleAIOutput(
        headline_ko=title,
        summary_ko=[truncate(summary or body_text or title, 500)],
        category=category,
        brands=brands,
        collaboration_brands=collaboration_brands,
        people=[],
        products=[],
        trend_tags={},
    )


def classify_category(text: str) -> ArticleCategory:
    lowered = text.casefold()
    has_strong_release = _matches_any(lowered, STRONG_RELEASE_PATTERNS)
    has_release = has_strong_release or _matches_any(lowered, RELEASE_PATTERNS)
    has_collection = _matches_any(lowered, COLLECTION_PATTERNS)
    has_seasonal_collection = _matches_any(lowered, SEASONAL_COLLECTION_PATTERNS)
    has_collaboration = _matches_any(lowered, COLLABORATION_PATTERNS) and _brand_count(text) >= 2
    has_domestic_popup_event = _matches_any(
        lowered, POPUP_EVENT_PATTERNS
    ) and _matches_any(lowered, KOREA_EVENT_PATTERNS)

    if has_strong_release:
        return ArticleCategory.RELEASE
    if has_seasonal_collection and not has_release:
        return ArticleCategory.COLLECTION
    if has_collaboration:
        return ArticleCategory.COLLABORATION
    if has_domestic_popup_event and not has_collection:
        return ArticleCategory.POPUP_EVENT
    if has_release:
        return ArticleCategory.RELEASE
    if has_collection:
        return ArticleCategory.COLLECTION
    return ArticleCategory.OTHER


def extract_known_brands(text: str) -> list[str]:
    found: list[str] = []
    for brand in KNOWN_BRANDS:
        pattern = rf"(?<![A-Za-z0-9]){re.escape(brand)}(?![A-Za-z0-9])"
        if re.search(pattern, text, flags=re.IGNORECASE):
            found.append(brand)
    return found


def _matches_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _brand_count(text: str) -> int:
    return len(extract_known_brands(text))
