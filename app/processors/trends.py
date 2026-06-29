"""Rule-based trend keyword extraction."""

from __future__ import annotations

import re
from collections import defaultdict

from app.utils.text import normalize_space

TREND_KEYWORDS: dict[str, list[str]] = {
    "아이템": [
        "bag",
        "bags",
        "boot",
        "boots",
        "cap",
        "cardigan",
        "coat",
        "denim",
        "dress",
        "hoodie",
        "jacket",
        "jeans",
        "loafer",
        "loafers",
        "sandal",
        "sandals",
        "shirt",
        "shoe",
        "shoes",
        "sneaker",
        "sneakers",
        "suit",
        "tee",
        "t-shirt",
        "watch",
        "가방",
        "데님",
        "부츠",
        "샌들",
        "셔츠",
        "스니커",
        "재킷",
        "코트",
        "티셔츠",
    ],
    "소재": [
        "cashmere",
        "cotton",
        "denim",
        "fleece",
        "knit",
        "leather",
        "nylon",
        "silk",
        "suede",
        "wool",
        "가죽",
        "나일론",
        "니트",
        "데님",
        "스웨이드",
        "울",
        "캐시미어",
        "플리스",
    ],
    "컬러": [
        "beige",
        "black",
        "blue",
        "brown",
        "cream",
        "green",
        "grey",
        "gray",
        "navy",
        "pink",
        "red",
        "silver",
        "white",
        "베이지",
        "블랙",
        "브라운",
        "실버",
        "핑크",
        "화이트",
    ],
    "스타일": [
        "archive",
        "classic",
        "gorpcore",
        "minimal",
        "outdoor",
        "preppy",
        "retro",
        "streetwear",
        "tailoring",
        "utility",
        "vintage",
        "미니멀",
        "빈티지",
        "스트리트",
        "아웃도어",
        "유틸리티",
        "클래식",
        "테일러링",
    ],
    "시즌": [
        "ss26",
        "fw26",
        "spring summer",
        "fall winter",
        "autumn winter",
        "resort",
        "pre-fall",
        "spring/summer",
        "fall/winter",
    ],
}


def extract_trend_terms(text: str) -> dict[str, list[str]]:
    normalized = normalize_space(text)
    lowered = normalized.casefold()
    result: dict[str, list[str]] = defaultdict(list)
    for group, keywords in TREND_KEYWORDS.items():
        for keyword in keywords:
            pattern = _keyword_pattern(keyword)
            if re.search(pattern, lowered, flags=re.IGNORECASE):
                result[group].append(keyword)
    return {group: sorted(set(values)) for group, values in result.items()}


def _keyword_pattern(keyword: str) -> str:
    escaped = re.escape(keyword.casefold()).replace(r"\ ", r"\s+")
    if re.search(r"[가-힣]", keyword):
        return escaped
    return rf"(?<![a-z0-9-]){escaped}(?![a-z0-9-])"
