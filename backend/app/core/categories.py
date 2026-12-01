CATEGORIES = ["반팔상의", "긴팔상의", "아우터", "바지", "치마"]

CATEGORY_GROUP = {
    "반팔상의": "상의",
    "긴팔상의": "상의",
    "아우터": "아우터",
    "바지": "하의",
    "치마": "하의",
}

CROSS_EXCLUDED_FIELDS = {
    frozenset({"반팔상의", "긴팔상의"}): frozenset({"sleeve"}),
    frozenset({"바지", "치마"}): frozenset({"total_length"}),
}


def resolve_category_comparison(
    garment_category: str | None,
    wish_category: str | None,
) -> tuple[bool, frozenset[str], str | None]:
    """카테고리 조합의 비교 가능 여부, 제외 부위, 불가 사유를 반환한다."""
    invalid_sides = []
    if garment_category not in CATEGORIES:
        invalid_sides.append("내 옷")
    if wish_category not in CATEGORIES:
        invalid_sides.append("위시 상품")
    if invalid_sides:
        return (
            False,
            frozenset(),
            f"{' / '.join(invalid_sides)}: 카테고리가 지정되지 않았거나 지원하지 않는 값입니다. "
            "옷 정보를 수정해 카테고리를 다시 선택해 주세요.",
        )

    if CATEGORY_GROUP[garment_category] != CATEGORY_GROUP[wish_category]:
        return (
            False,
            frozenset(),
            "상의·아우터·하의처럼 서로 다른 계열은 비교할 수 없습니다.",
        )

    pair = frozenset({garment_category, wish_category})
    return True, CROSS_EXCLUDED_FIELDS.get(pair, frozenset()), None
