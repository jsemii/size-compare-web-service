"""실제 DB 등록 없이 라우터 비교와 위시 등록의 교차 카테고리 동작을 검증한다."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services.measurement_reference import build_reference_measurements


@pytest.fixture
def router(image_service, monkeypatch):
    from app.routers import compare
    monkeypatch.setattr(compare, "get_image_url", lambda key: None)
    return compare


def clothes(category, values):
    fields = ("total_length", "shoulder", "chest", "sleeve", "waist", "hip")
    return SimpleNamespace(
        name=category, category=category, photo_key=None, photo_url=None,
        **{f"{field}_cm": Decimal(str(value)) for field, value in zip(fields, values)},
    )


def compare_pair(router, garment, wish):
    results = iter([garment, wish])
    db = Mock()
    db.query.return_value.filter.return_value.first.side_effect = lambda: next(results)
    response = router.compare(1, 2, "cm", db, SimpleNamespace(id=7))
    assert response.unit == "cm"  # 직접 호출의 정상 응답: HTTP 예외 없이 응답 모델 반환
    return response


@pytest.mark.parametrize("left,right,excluded", [
    ("반팔상의", "긴팔상의", "sleeve"),
    ("바지", "치마", "total_length"),
])
def test_cross_category_comparison_is_symmetric_except_diff_sign(router, left, right, excluded):
    garment = clothes(left, [58, 38, 47, 18, 35, 47])
    wish = clothes(right, [60, 36, 50, 58, 34, 50])
    forward = compare_pair(router, garment, wish)
    reverse = compare_pair(router, wish, garment)
    assert forward.compared_count == reverse.compared_count == 5
    assert forward.notes == reverse.notes
    assert len(forward.notes) == 1
    assert ("소매" if excluded == "sleeve" else "총장") in forward.notes[0]

    for result, my_cloth, wish_cloth in [(forward, garment, wish), (reverse, wish, garment)]:
        assert {item.field for item in result.items if not item.comparable} == {excluded}
        for item in result.items:
            if item.field == excluded:
                assert item.comparable is False
                assert item.diff is None
                assert item.message == result.notes[0]
            else:
                assert item.comparable is True
                expected = getattr(wish_cloth, f"{item.field}_cm") - getattr(my_cloth, f"{item.field}_cm")
                assert item.diff == float(expected)

    for first, second in zip(forward.items, reverse.items):
        if first.comparable:
            assert first.diff == -second.diff


@pytest.mark.parametrize("category", ["반팔상의", "긴팔상의"])
def test_same_sleeve_category_compares_sleeve_without_notes(router, category):
    response = compare_pair(
        router, clothes(category, [58, 38, 47, 18, 35, 47]),
        clothes(category, [60, 40, 50, 20, 36, 48]),
    )
    assert response.compared_count == 6
    assert response.notes == []
    sleeve = next(item for item in response.items if item.field == "sleeve")
    assert sleeve.comparable is True
    assert sleeve.diff == 2.0


@pytest.mark.parametrize("closet_category,target_category,closet_sleeve,target_sleeve", [
    ("긴팔상의", "반팔상의", 60, 20),
    ("반팔상의", "긴팔상의", 18, 58),
])
@pytest.mark.parametrize("unit", ["cm", "unknown"])
def test_wishlist_registration_ignores_opposite_sleeve_reference(
    image_service, monkeypatch, closet_category, target_category, closet_sleeve, target_sleeve, unit,
):
    from app.models.user import User  # ORM 관계 대상만 등록, DB 접속 없음
    from app.services import wishlist
    from app.schemas.wishlist import WishlistCreate

    reference = build_reference_measurements([
        dict(category=closet_category, total_length=60, shoulder=38, chest=47, sleeve=closet_sleeve),
    ], target_category)
    assert "sleeve" not in reference
    assert reference["chest"] == Decimal("47")

    def fake_reference(db, user_id, category):
        assert user_id == 7
        assert category == target_category
        return reference

    monkeypatch.setattr(wishlist, "get_reference_measurements", fake_reference)
    record, resolution = wishlist.create_wishlist(Mock(), 7, WishlistCreate(
        name="교차 소매 검증", category=target_category, input_unit=unit,
        total_length_cm=60, shoulder_cm=38, chest_cm=47, sleeve_cm=target_sleeve,
    ))
    assert record.sleeve_cm == Decimal(str(target_sleeve))
    assert resolution.resolved_unit == "cm"
    assert resolution.inferred is (unit == "unknown")
    assert resolution.notes == ()
