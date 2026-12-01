from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core.categories import resolve_category_comparison


def make_clothes(**changes):
    values = dict(
        name="테스트 옷", category="긴팔상의", photo_key=None, photo_url=None,
        total_length_cm=Decimal("60"), shoulder_cm=Decimal("38"),
        chest_cm=Decimal("47"), sleeve_cm=Decimal("58"),
        waist_cm=None, hip_cm=None,
    )
    values.update(changes)
    return SimpleNamespace(**values)


class FakeQuery:
    def __init__(self, result):
        self.result = result
        self.filters = ()

    def filter(self, *conditions):
        self.filters = conditions
        return self

    def first(self):
        return self.result


class FakeDB:
    def __init__(self, *results):
        self.results = iter(results)
        self.queries = []

    def query(self, model):
        query = FakeQuery(next(self.results))
        self.queries.append((model, query))
        return query


@pytest.fixture
def compare_router(image_service, monkeypatch):
    from app.routers import compare

    # 모든 기본 사진 조회는 가짜 처리. 개별 분기 테스트에서 다시 지정한다.
    monkeypatch.setattr(compare, "get_image_url", lambda key: None)
    return compare


def call_compare(router, garment, wish):
    return router.compare(
        garment_id=10, wishlist_id=20, unit="cm",
        db=FakeDB(garment, wish), current_user=SimpleNamespace(id=7),
    )


def test_to_response_my_photo_uses_presigned_url(compare_router, monkeypatch):
    monkeypatch.setattr(compare_router, "get_image_url", lambda key: f"https://fake.invalid/{key}" if key else None)
    response = compare_router.to_response(make_clothes(photo_key="garments/a.png"), make_clothes(), "cm")
    assert response.my_photo_url == "https://fake.invalid/garments/a.png"


def test_to_response_wish_photo_prefers_presigned_url(compare_router, monkeypatch):
    monkeypatch.setattr(compare_router, "get_image_url", lambda key: "https://fake.invalid/signed" if key else None)
    response = compare_router.to_response(
        make_clothes(), make_clothes(photo_key="wishlists/a.png", photo_url="https://fake.invalid/legacy"), "cm",
    )
    assert response.wish_photo_url == "https://fake.invalid/signed"


def test_to_response_wish_photo_falls_back_without_aws(compare_router):
    response = compare_router.to_response(
        make_clothes(), make_clothes(photo_key="wishlists/a.png", photo_url="https://fake.invalid/legacy"), "cm",
    )
    assert response.wish_photo_url == "https://fake.invalid/legacy"


@pytest.mark.parametrize("url", [None, "https://fake.invalid/legacy"])
def test_to_response_wish_without_key_keeps_photo_url(compare_router, monkeypatch, url):
    calls = []
    monkeypatch.setattr(compare_router, "get_image_url", lambda key: calls.append(key))
    response = compare_router.to_response(make_clothes(), make_clothes(photo_url=url), "cm")
    assert response.wish_photo_url == url
    assert calls == [None]  # 내 옷만 조회하고, 위시는 photo_key가 없으므로 조회하지 않는다.


@pytest.mark.parametrize("missing,detail", [
    ("garment", "해당 옷을 찾을 수 없습니다"),
    ("wish", "해당 위시 상품을 찾을 수 없습니다"),
])
def test_compare_missing_record_returns_404(compare_router, missing, detail):
    db = FakeDB(None) if missing == "garment" else FakeDB(make_clothes(), None)
    with pytest.raises(HTTPException) as exc:
        compare_router.compare(10, 20, "cm", db, SimpleNamespace(id=7))
    assert exc.value.status_code == 404
    assert exc.value.detail == detail
    assert len(db.queries) == (1 if missing == "garment" else 2)


def test_compare_different_groups_returns_matching_400_reason(compare_router):
    with pytest.raises(HTTPException) as exc:
        call_compare(compare_router, make_clothes(category="긴팔상의"), make_clothes(category="바지"))
    assert exc.value.status_code == 400
    assert exc.value.detail == resolve_category_comparison("긴팔상의", "바지")[2]


# API는 비교 불가 항목도 이유와 함께 내려주고, 화면에서 숨긴다.
def test_compare_short_and_long_sleeve_marks_sleeve_not_comparable(compare_router):
    response = call_compare(compare_router, make_clothes(category="반팔상의"), make_clothes())
    # 직접 함수 호출 시에는 HTTP Response 대신 정상 응답 모델을 반환한다.
    assert response.unit == "cm"
    assert response.compared_count == 3
    sleeve = next(item for item in response.items if item.field == "sleeve")
    assert sleeve.comparable is False
    assert sleeve.diff is None
    assert "소매 기준이 달라 비교에서 제외" in sleeve.message
    assert sleeve.message in response.notes


# API는 비교 불가 항목도 이유와 함께 내려주고, 화면에서 숨긴다.
def test_compare_wish_missing_sleeve_marks_not_comparable(compare_router):
    baseline = call_compare(compare_router, make_clothes(), make_clothes())
    response = call_compare(compare_router, make_clothes(), make_clothes(sleeve_cm=None))
    assert response.compared_count == 3
    sleeve = next(item for item in response.items if item.field == "sleeve")
    assert sleeve.comparable is False
    assert sleeve.message == "치수 정보가 없습니다"
    assert response.missing_count == baseline.missing_count + 1
