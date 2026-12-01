from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.measurement import UnitResolutionResponse
from app.schemas.wishlist import WishlistCreate, WishlistResponse, WishlistUpdate
from app.services import wishlist as wishlist_service
from app.services.image_service import get_image_url
from app.services.measurement_unit import UnitInferenceError

router = APIRouter(prefix="/wishlists", tags=["wishlists"])


def to_response(wishlist, resolution=None) -> WishlistResponse:
    response = WishlistResponse.model_validate(wishlist)

    if wishlist.photo_key:
        photo_url = get_image_url(wishlist.photo_key)
        if photo_url is not None:
            response.photo_url = photo_url

    if resolution is not None:
        response.unit_resolution = UnitResolutionResponse(
            input_unit=resolution.input_unit,
            resolved_unit=resolution.resolved_unit,
            inferred=resolution.inferred,
            notes=list(resolution.notes),
        )

    return response


@router.post(
    "",
    response_model=WishlistResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_wishlist(
    data: WishlistCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        wishlist, resolution = wishlist_service.create_wishlist(
            db,
            current_user.id,
            data,
        )
    except UnitInferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return to_response(wishlist, resolution)


@router.post("/{wishlist_id}/photo", response_model=WishlistResponse)
def upload_wishlist_photo(
    wishlist_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wishlist = wishlist_service.set_wishlist_photo(
        db,
        current_user.id,
        wishlist_id,
        file,
    )
    if wishlist is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="위시 상품을 찾을 수 없습니다",
        )

    return to_response(wishlist)


@router.get("", response_model=list[WishlistResponse])
def get_wishlists(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wishlists = wishlist_service.get_wishlists(db, current_user.id)
    return [to_response(wishlist) for wishlist in wishlists]


@router.get("/{wishlist_id}", response_model=WishlistResponse)
def get_wishlist(
    wishlist_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wishlist = wishlist_service.get_wishlist(
        db,
        current_user.id,
        wishlist_id,
    )
    if wishlist is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="찾을 수 없습니다",
        )

    return to_response(wishlist)


@router.put("/{wishlist_id}", response_model=WishlistResponse)
def update_wishlist(
    wishlist_id: int,
    data: WishlistUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wishlist = wishlist_service.update_wishlist(
        db,
        current_user.id,
        wishlist_id,
        data,
    )
    if wishlist is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="찾을 수 없습니다",
        )

    return to_response(wishlist)


@router.delete("/{wishlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_wishlist(
    wishlist_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = wishlist_service.delete_wishlist(
        db,
        current_user.id,
        wishlist_id,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="찾을 수 없습니다",
        )
