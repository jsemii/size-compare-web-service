from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.garment import Garment
from app.schemas.garment import GarmentCreate, GarmentUpdate
from app.services.image_service import upload_image
from app.core.categories import CATEGORY_GROUP
from app.services.measurement_reference import build_reference_measurements

from app.services.measurement_unit import (
    MEASUREMENT_FIELDS,
    UnitResolution,
    normalize_measurements,
)


def get_reference_measurements(
    db: Session, user_id: int, category: str
) -> dict[str, Decimal]:
    group = CATEGORY_GROUP.get(category)
    if group is None:
        return {}
    categories = [name for name, value in CATEGORY_GROUP.items() if value == group]
    garments = (
        db.query(Garment)
        .filter(Garment.user_id == user_id, Garment.category.in_(categories))
        .all()
    )
    records = (
        {"category": garment.category, **{
            field: getattr(garment, f"{field}_cm") for field in MEASUREMENT_FIELDS
        }}
        for garment in garments
    )
    return build_reference_measurements(records, category)

def create_garment(
    db: Session,
    user_id: int,
    data: GarmentCreate,
) -> tuple[Garment, UnitResolution]:
    raw_measurements = {
        field: getattr(data, f"{field}_cm")
        for field in MEASUREMENT_FIELDS
    }
    normalized, resolution = normalize_measurements(
        raw_measurements,
        data.input_unit,
        data.category,
        reference=get_reference_measurements(db, user_id, data.category),
    )

    values = data.model_dump(exclude={"input_unit"})
    for field, value in normalized.items():
        values[f"{field}_cm"] = value

    garment = Garment(user_id=user_id, **values)
    db.add(garment)
    db.commit()
    db.refresh(garment)
    return garment, resolution


def set_garment_photo(db: Session, user_id: int, garment_id: int, file) -> Garment | None:
    garment = get_garment(db, user_id, garment_id)
    if garment is None:
        return None

    key = upload_image(file)        # S3에 업로드 → key 받기
    garment.photo_key = key         # DB에 key 저장
    db.commit()
    db.refresh(garment)
    return garment


def get_garments(db: Session, user_id: int) -> list[Garment]:
    return (
        db.query(Garment)
        .filter(Garment.user_id == user_id)
        .order_by(Garment.created_at.desc())
        .all()
    )


def get_garment(db: Session, user_id: int, garment_id: int) -> Garment | None:
    return (
        db.query(Garment)
        .filter(Garment.id == garment_id, Garment.user_id == user_id)
        .first()
    )


def update_garment(db: Session, user_id: int, garment_id: int, data: GarmentUpdate) -> Garment | None:
    # TODO: 수정 API의 부위별 점검은 별도 작업에서 적용한다.
    garment = get_garment(db, user_id, garment_id)
    if garment is None:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(garment, field, value)

    db.commit()
    db.refresh(garment)
    return garment


def delete_garment(db: Session, user_id: int, garment_id: int) -> bool:
    garment = get_garment(db, user_id, garment_id)
    if garment is None:
        return False

    db.delete(garment)
    db.commit()
    return True
