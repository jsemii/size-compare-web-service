from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import log
from typing import Literal, Mapping

from app.core.categories import CATEGORIES

MeasurementValue = Decimal | int | float | str | None
MEASUREMENT_FIELDS = ("total_length", "shoulder", "chest", "sleeve", "waist", "hip")

# 한국 20대 여성 정핏 M 사이즈 의류 실측을 가정한 초기 기준값(cm).
# 실측표 중앙값으로 교체할 임시값이며, ±20% 오차는 판별에 영향이 적음.
# 개인 옷장 기준점이 없는 부위에서만 사용한다.
DEFAULT_REFERENCE_CM = {
    "반팔상의": {"total_length": 58, "shoulder": 38, "chest": 47, "sleeve": 18},
    "긴팔상의": {"total_length": 60, "shoulder": 38, "chest": 47, "sleeve": 58},
    "아우터": {"total_length": 65, "shoulder": 41, "chest": 52, "sleeve": 60},
    "바지": {"total_length": 98, "waist": 35, "hip": 47},
    "치마": {"total_length": 60, "waist": 34, "hip": 46},
}
FIELD_WEIGHT = {
    "total_length": 1.0, "shoulder": 1.0, "chest": 1.0,
    "sleeve": 0.5, "waist": 0.5, "hip": 0.5,
}
SUPPORTED_CATEGORIES = frozenset(CATEGORIES)
CM_PER_INCH = Decimal("2.54")
MIN_SCORE_GAP = 0.3
MIN_MEASUREMENT_COUNT = 2
FIELD_NAMES = {
    "total_length": "총장", "shoulder": "어깨", "chest": "가슴",
    "sleeve": "소매", "waist": "허리", "hip": "엉덩이",
}
CIRCUMFERENCE_FIELDS = frozenset({"chest", "waist", "hip"})


@dataclass(frozen=True)
class UnitResolution:
    input_unit: str
    resolved_unit: str
    inferred: bool
    notes: tuple[str, ...] = ()


class UnitInferenceError(ValueError):
    pass


def positive_decimal(value: MeasurementValue) -> Decimal | None:
    """판별과 기준점에 사용할 유한한 양수만 반환한다."""
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return number if number.is_finite() and number > 0 else None


def get_field_reference(
    field: str,
    category: str | None,
    reference: Mapping[str, MeasurementValue] | None = None,
) -> Decimal | None:
    """유효한 개인 기준값을 우선하고, 없는 부위는 카테고리 기본값을 쓴다."""
    baseline = positive_decimal(reference.get(field)) if reference is not None else None
    if baseline is None:
        baseline = positive_decimal(DEFAULT_REFERENCE_CM.get(category, {}).get(field))
    return baseline


def check_fields(
    normalized: Mapping[str, Decimal | None],
    category: str | None,
    reference: Mapping[str, MeasurementValue] | None = None,
) -> tuple[dict[str, Decimal | None], list[str]]:
    """cm 치수를 기준값과 대조해 단면으로 보정하거나 제외·경고한다."""
    corrected = dict(normalized)
    notes = []
    for field in MEASUREMENT_FIELDS:
        value = normalized.get(field)
        baseline = get_field_reference(field, category, reference)
        if value is None or baseline is None or not value.is_finite():
            continue
        ratio = value / baseline
        name = FIELD_NAMES[field]
        value_text = format(value.normalize(), "f")
        baseline_text = format(baseline.normalize(), "f")

        circumference_ratio = ratio
        if field in CIRCUMFERENCE_FIELDS:
            default_baseline = positive_decimal(DEFAULT_REFERENCE_CM.get(category, {}).get(field))
            # 신축성 있는 작은 단면 때문에 둘레 판별 기준을 작게 잡지 않도록 한다.
            circumference_baseline = (
                max(baseline, default_baseline) if default_baseline is not None else baseline
            )
            circumference_ratio = value / circumference_baseline

        if field in CIRCUMFERENCE_FIELDS and Decimal("1.6") <= circumference_ratio <= Decimal("2.4"):
            corrected[field] = (value / 2).quantize(Decimal("0.1"))
            half_text = format(corrected[field].normalize(), "f")
            notes.append(f"{name} {value_text}cm는 둘레로 보여 단면 {half_text}cm로 환산했어요.")
        elif field == "sleeve" and ratio < Decimal("0.4"):
            corrected[field] = None
            notes.append(
                f"소매 {value_text}cm는 소매 길이(기준 {baseline_text}cm)로 보기 어려워 "
                "비교에서 제외했어요. 소매 단면 기준일 수 있어요."
            )
        elif ratio < Decimal("0.5") or ratio > Decimal("2.0"):
            notes.append(f"{name} {value_text}cm는 일반적인 범위를 크게 벗어나요.")
    return corrected, notes


def infer_input_unit(
    measurements: Mapping[str, MeasurementValue],
    category: str | None,
    reference: Mapping[str, MeasurementValue] | None = None,
) -> Literal["cm", "inch"] | None:
    """로그 거리의 가중합으로 판별하고 근거가 부족하면 None을 반환한다."""
    if category not in SUPPORTED_CATEGORIES:
        return None

    cm_score = inch_score = weight_sum = 0.0
    used_count = 0
    for field in MEASUREMENT_FIELDS:
        value = positive_decimal(measurements.get(field))
        baseline = get_field_reference(field, category, reference)
        if value is None or baseline is None:
            continue

        # ln(a / b) = ln(a) - ln(b). 거대한 값도 비율 계산의 overflow 없이 처리한다.
        log_ratio = float(value.ln() - baseline.ln())
        weight = FIELD_WEIGHT[field]
        cm_score += weight * abs(log_ratio)
        inch_score += weight * abs(log_ratio + log(2.54))
        weight_sum += weight
        used_count += 1

    if used_count < MIN_MEASUREMENT_COUNT:
        return None
    if abs(cm_score - inch_score) / weight_sum < MIN_SCORE_GAP:
        return None
    return "cm" if cm_score < inch_score else "inch"


def normalize_measurements(
    measurements: Mapping[str, MeasurementValue],
    input_unit: Literal["cm", "inch", "unknown"],
    category: str | None,
    reference: Mapping[str, MeasurementValue] | None = None,
) -> tuple[dict[str, Decimal | None], UnitResolution]:
    inferred = input_unit == "unknown"
    resolved_unit = (
        infer_input_unit(measurements, category, reference) if inferred else input_unit
    )
    if resolved_unit is None:
        raise UnitInferenceError(
            "입력 단위를 판별할 수 없습니다. cm 또는 inch를 직접 선택해 주세요."
        )

    normalized = {}
    for field, raw_value in measurements.items():
        if raw_value is None:
            normalized[field] = None
            continue
        value = Decimal(str(raw_value))
        if resolved_unit == "inch":
            value *= CM_PER_INCH
        normalized[field] = value.quantize(Decimal("0.1"))

    normalized, notes = check_fields(normalized, category, reference)
    return normalized, UnitResolution(
        input_unit=input_unit, resolved_unit=resolved_unit, inferred=inferred,
        notes=tuple(notes),
    )
