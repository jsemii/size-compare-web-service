from typing import Annotated

from pydantic import AfterValidator

from app.core.categories import CATEGORIES


def validate_category(value: str | None) -> str:
    if value not in CATEGORIES:
        raise ValueError("지원하는 카테고리를 선택해 주세요.")
    return value


Category = Annotated[str, AfterValidator(validate_category)]
# 기본값은 검증하지 않으므로 생략은 허용하고, 명시적인 null은 거부한다.
UpdateCategory = Annotated[str | None, AfterValidator(validate_category)]
