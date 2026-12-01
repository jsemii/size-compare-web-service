from app.schemas.compare import CompareItem, CompareResponse

# 비교할 치수 컬럼 이름 목록
MEASUREMENT_FIELDS = [
    "total_length_cm",
    "shoulder_cm",
    "chest_cm",
    "sleeve_cm",
    "waist_cm",
    "hip_cm"
]

# 1인치 = 2.54cm
CM_PER_INCH = 2.54

def convert_unit(value: float | None, unit: str) -> float | None:
    """cm 값을 요청한 단위로 변환한다. 값이 없으면 None을 그대로 돌려준다."""
    if value is None:
        return None
    
    value = float(value)

    if unit == "inch":
        return round(value / CM_PER_INCH, 1)
    
    return round(value, 1)

def build_message(diff: float, unit: str) -> str:
    """차이값을 사람이 읽을 문장으로 바꾼다"""
    if diff > 0:
        return f"내 옷보다 +{diff}{unit} 큽니다"
    
    if diff < 0:
        return f"내 옷보다 {diff}{unit} 작습니다"
    
    return "내 옷과 같습니다"


def compare_garment_with_wish(
    garment,
    wish,
    unit: str = "cm",
    excluded_fields: frozenset[str] = frozenset(),
) -> CompareResponse:
    """내 옷과 위시 상품의 치수를 항목별로 비교한다."""
    items = []
    notes = []
    compared_count = 0
    missing_count = 0

    exclusion_messages = {
        "sleeve": "반팔·긴팔은 소매 기준이 달라 비교에서 제외했습니다.",
        "total_length": "바지·치마는 총장 기준이 달라 비교에서 제외했습니다.",
    }

    for field_name in MEASUREMENT_FIELDS:
        label = field_name.replace("_cm", "")

        # 제외 부위는 누락이나 비교 완료 개수에 포함하지 않는다.
        if label in excluded_fields:
            message = exclusion_messages.get(
                label,
                f"{label} 항목은 비교에서 제외했습니다.",
            )
            items.append(
                CompareItem(
                    field=label,
                    my_cloth=None,
                    wish_cloth=None,
                    diff=None,
                    message=message,
                    comparable=False,
                )
            )
            if message not in notes:
                notes.append(message)
            continue

        my_raw = getattr(garment, field_name)
        wish_raw = getattr(wish, field_name)

        if my_raw is None or wish_raw is None:
            missing_count += 1
            items.append(
                CompareItem(
                    field=label,
                    my_cloth=None,
                    wish_cloth=None,
                    diff=None,
                    message="치수 정보가 없습니다",
                    comparable=False,
                )
            )
            continue

        my_value = convert_unit(my_raw, unit)
        wish_value = convert_unit(wish_raw, unit)
        diff = round(wish_value - my_value, 1)

        compared_count += 1
        items.append(
            CompareItem(
                field=label,
                my_cloth=my_value,
                wish_cloth=wish_value,
                diff=diff,
                message=build_message(diff, unit),
                comparable=True,
            )
        )

    return CompareResponse(
        unit=unit,
        my_garment_name=garment.name,
        wish_item_name=wish.name,
        items=items,
        compared_count=compared_count,
        missing_count=missing_count,
        notes=notes,
    )