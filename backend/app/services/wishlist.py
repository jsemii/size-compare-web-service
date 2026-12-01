from app.schemas.wishlist import WishlistCreate, WishlistUpdate
from sqlalchemy.orm import Session
from app.models.wishlist import Wishlist
from app.services.measurement_unit import (
    MEASUREMENT_FIELDS,
    UnitResolution,
    normalize_measurements,
)
from app.services.image_service import upload_image
from app.services.garment import get_reference_measurements

def create_wishlist(db: Session, user_id: int, data: WishlistCreate) -> tuple[Wishlist, UnitResolution]:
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

    wishlist = Wishlist(user_id=user_id, **values)
    db.add(wishlist)
    db.commit()
    db.refresh(wishlist)
    return wishlist, resolution

def get_wishlists(db: Session, user_id: int) -> list[Wishlist]:
    return (
        db.query(Wishlist)
        .filter(Wishlist.user_id == user_id)
        .order_by(Wishlist.created_at.desc())
        .all()
    )


def set_wishlist_photo(
    db: Session,
    user_id: int,
    wishlist_id: int,
    file,
) -> Wishlist | None:
    wishlist = get_wishlist(db, user_id, wishlist_id)
    if wishlist is None:
        return None

    key = upload_image(file, folder="wishlists")
    wishlist.photo_key = key
    db.commit()
    db.refresh(wishlist)
    return wishlist

def get_wishlist(db: Session, user_id: int, wishlist_id: int) -> Wishlist | None:
    return (
        db.query(Wishlist)
        .filter(Wishlist.id == wishlist_id, Wishlist.user_id == user_id)
        .first()
    )

def update_wishlist(db: Session, user_id: int, wishlist_id: int, data: WishlistUpdate) -> Wishlist | None:
    # TODO: 수정 API의 부위별 점검은 별도 작업에서 적용한다.
    wishlist = get_wishlist(db, user_id, wishlist_id)
    if wishlist is None:
        return None
    
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(wishlist, field, value)

    db.commit()
    db.refresh(wishlist)
    return wishlist

def delete_wishlist(db: Session, user_id: int, wishlist_id: int) -> bool:
    wishlist = get_wishlist(db, user_id, wishlist_id)
    if wishlist is None:
        return False
    
    db.delete(wishlist)
    db.commit()
    return True
