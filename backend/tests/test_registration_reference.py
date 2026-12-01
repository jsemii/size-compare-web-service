"""DB나 S3에 접속하지 않고 등록 서비스의 기준점 연결을 검증한다."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest


@pytest.fixture
def services():
    # 서비스 import에 포함된 S3 클라이언트 생성도 외부 접근 없이 대체한다.
    with patch("boto3.client"):
        from app.models.user import User  # ORM 관계 대상 등록
        from app.services import garment, wishlist
    return garment, wishlist


@pytest.mark.parametrize("kind", ["garment", "wishlist"])
def test_create_uses_reference_before_insert(services, monkeypatch, kind):
    garment_service, wishlist_service = services
    service = garment_service if kind == "garment" else wishlist_service
    from app.schemas.garment import GarmentCreate
    from app.schemas.wishlist import WishlistCreate
    schema = GarmentCreate if kind == "garment" else WishlistCreate
    data = schema(
        name="개인 기준 위시", category="긴팔상의", input_unit="unknown",
        total_length_cm=36, shoulder_cm=23,
    )
    db = Mock()

    def reference(session, user_id, category):
        assert session is db
        assert user_id == 7
        assert category == "긴팔상의"
        db.add.assert_not_called()
        return {"total_length": Decimal("36"), "shoulder": Decimal("23")}

    monkeypatch.setattr(service, "get_reference_measurements", reference)
    create = service.create_garment if kind == "garment" else service.create_wishlist
    record, resolution = create(db, 7, data)
    assert record.user_id == 7
    assert record.total_length_cm == Decimal("36.0")
    assert record.shoulder_cm == Decimal("23.0")
    assert resolution.resolved_unit == "cm"
    assert resolution.inferred is True
    db.add.assert_called_once_with(record)
    db.commit.assert_called_once()


def test_reference_query_filters_user_and_group_and_recomputes(services):
    service, _ = services
    db = Mock()
    query = db.query.return_value.filter.return_value
    query.all.side_effect = [
        [SimpleNamespace(category="반팔상의", **{
            f"{field}_cm": value for field, value in {
                "total_length": 58, "shoulder": 38, "chest": 47,
                "sleeve": 18, "waist": None, "hip": None,
            }.items()
        })],
        [],
    ]
    result = service.get_reference_measurements(db, 7, "긴팔상의")
    assert result["total_length"] == Decimal("58")
    assert "sleeve" not in result
    assert service.get_reference_measurements(db, 7, "긴팔상의") == {}

    from app.models.garment import Garment
    db.query.assert_called_with(Garment)
    user_filter, category_filter = db.query.return_value.filter.call_args.args
    assert list(user_filter.compile().params.values()) == [7]
    assert list(category_filter.compile().params.values()) == [["반팔상의", "긴팔상의"]]


@pytest.mark.parametrize("kind", ["garment", "wishlist"])
def test_router_to_response_preserves_field_notes(services, kind):
    from datetime import datetime
    from app.services.measurement_unit import normalize_measurements
    # services fixture가 S3 클라이언트 생성을 대체한 뒤 라우터를 불러온다.
    from app.routers import garment, wishlist
    values, resolution = normalize_measurements(
        {"total_length": 56, "shoulder": 33, "chest": 35, "sleeve": 7},
        "unknown", "긴팔상의",
    )
    record = SimpleNamespace(
        id=1, name="테스트", category="긴팔상의", photo_key=None, photo_url=None,
        created_at=datetime(2026, 1, 1), waist_cm=None, hip_cm=None,
        **{f"{field}_cm": value for field, value in values.items()},
    )
    router = garment if kind == "garment" else wishlist
    response = router.to_response(record, resolution)
    assert response.sleeve_cm is None
    assert response.unit_resolution.model_dump()["notes"] == list(resolution.notes)
    assert len(response.unit_resolution.notes) == 1
