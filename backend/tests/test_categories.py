import pytest

from app.core.categories import CATEGORIES, resolve_category_comparison


@pytest.mark.parametrize(
    "left,right,excluded",
    [
        ("반팔상의", "긴팔상의", frozenset({"sleeve"})),
        ("긴팔상의", "반팔상의", frozenset({"sleeve"})),
        ("바지", "치마", frozenset({"total_length"})),
        ("치마", "바지", frozenset({"total_length"})),
    ],
)
def test_cross_category_exclusions(left, right, excluded):
    allowed, fields, reason = resolve_category_comparison(left, right)
    assert allowed is True
    assert fields == excluded
    assert isinstance(fields, frozenset)
    assert reason is None


@pytest.mark.parametrize("category", CATEGORIES)
def test_same_category_has_no_exclusions(category):
    assert resolve_category_comparison(category, category) == (
        True, frozenset(), None
    )


@pytest.mark.parametrize(
    "left,right",
    [
        ("긴팔상의", "바지"),
        ("바지", "긴팔상의"),
        ("아우터", "반팔상의"),
        ("반팔상의", "아우터"),
    ],
)
def test_different_groups_are_rejected(left, right):
    assert resolve_category_comparison(left, right) == (
        False,
        frozenset(),
        "상의·아우터·하의처럼 서로 다른 계열은 비교할 수 없습니다.",
    )


@pytest.mark.parametrize(
    "left,right,invalid_sides",
    [
        (None, "긴팔상의", ["내 옷"]),
        ("긴팔상의", None, ["위시 상품"]),
        (None, None, ["내 옷", "위시 상품"]),
        ("상의", "긴팔상의", ["내 옷"]),
        ("긴팔상의", "상의", ["위시 상품"]),
        ("", "긴팔상의", ["내 옷"]),
        ("긴팔상의", "", ["위시 상품"]),
        ("상의", "상의", ["내 옷", "위시 상품"]),
        ("", "", ["내 옷", "위시 상품"]),
    ],
)
def test_missing_or_unsupported_categories(left, right, invalid_sides):
    allowed, fields, reason = resolve_category_comparison(left, right)
    assert allowed is False
    assert fields == frozenset()
    assert "카테고리가 지정되지 않았거나 지원하지 않는 값입니다." in reason
    assert "옷 정보를 수정해 카테고리를 다시 선택해 주세요." in reason
    prefix = reason.split(":", 1)[0]
    assert prefix == " / ".join(invalid_sides)
