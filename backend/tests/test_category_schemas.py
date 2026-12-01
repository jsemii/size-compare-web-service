import pytest
from pydantic import ValidationError

from app.core.categories import CATEGORIES
from app.schemas.garment import GarmentCreate, GarmentUpdate
from app.schemas.wishlist import WishlistCreate, WishlistUpdate


@pytest.mark.parametrize("schema", [GarmentCreate, WishlistCreate])
@pytest.mark.parametrize("category", ["상의", "", None, "하의", "오타"])
def test_create_rejects_invalid_category(schema, category):
    with pytest.raises(ValidationError) as exc:
        schema(name="테스트 옷", category=category)
    assert exc.value.errors()[0]["loc"] == ("category",)


@pytest.mark.parametrize("schema", [GarmentCreate, WishlistCreate])
def test_create_requires_category(schema):
    with pytest.raises(ValidationError) as exc:
        schema(name="테스트 옷")
    assert exc.value.errors()[0]["loc"] == ("category",)


@pytest.mark.parametrize("schema", [GarmentCreate, WishlistCreate])
@pytest.mark.parametrize("category", CATEGORIES)
def test_create_accepts_supported_category(schema, category):
    assert schema(name="테스트 옷", category=category).category == category


@pytest.mark.parametrize("schema", [GarmentUpdate, WishlistUpdate])
def test_update_omitted_category_is_not_dumped(schema):
    update = schema(name="수정한 이름")
    assert update.model_dump(exclude_unset=True) == {"name": "수정한 이름"}
    assert schema().model_dump(exclude_unset=True) == {}


@pytest.mark.parametrize("schema", [GarmentUpdate, WishlistUpdate])
@pytest.mark.parametrize("category", [None, "상의", "", "하의", "오타"])
def test_update_rejects_explicit_invalid_category(schema, category):
    with pytest.raises(ValidationError) as exc:
        schema(category=category)
    assert exc.value.errors()[0]["loc"] == ("category",)


@pytest.mark.parametrize("schema", [GarmentUpdate, WishlistUpdate])
@pytest.mark.parametrize("category", CATEGORIES)
def test_update_dumps_explicit_supported_category(schema, category):
    assert schema(category=category).model_dump(exclude_unset=True) == {
        "category": category
    }
