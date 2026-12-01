from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.garment import Garment
from app.models.user import User
from app.models.wishlist import Wishlist
from app.schemas.compare import CompareResponse
from app.services.compare import compare_garment_with_wish
from app.services.image_service import get_image_url
from app.core.categories import resolve_category_comparison

router = APIRouter(prefix="/compare", tags=["compare"])


def to_response(
    garment,
    wish,
    unit: str,
    excluded_fields: frozenset[str] = frozenset(),
) -> CompareResponse:
    response = compare_garment_with_wish(
        garment,
        wish,
        unit,
        excluded_fields=excluded_fields,
    )
    response.my_photo_url = get_image_url(garment.photo_key)

    if wish.photo_key:
        response.wish_photo_url = get_image_url(wish.photo_key) or wish.photo_url
    else:
        response.wish_photo_url = wish.photo_url

    return response


@router.get("", response_model=CompareResponse)
def compare(
    garment_id: int = Query(..., description="비교할 내 옷 ID"),
    wishlist_id: int = Query(..., description="비교할 위시 상품 ID"),
    unit: Literal["cm", "inch"] = Query("cm", description="결과 단위"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    garment = (
        db.query(Garment)
        .filter(Garment.id == garment_id, Garment.user_id == current_user.id)
        .first()
    )
    if garment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 옷을 찾을 수 없습니다",
        )

    wish = (
        db.query(Wishlist)
        .filter(Wishlist.id == wishlist_id, Wishlist.user_id == current_user.id)
        .first()
    )
    if wish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 위시 상품을 찾을 수 없습니다",
        )

    can_compare, excluded_fields, reason = resolve_category_comparison(
        garment.category, wish.category
    )
    if not can_compare:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=reason,
        )

    return to_response(garment, wish, unit, excluded_fields)
