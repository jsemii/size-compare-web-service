from decimal import Decimal
from statistics import median
from typing import Iterable, Mapping

from app.core.categories import CATEGORY_GROUP, CROSS_EXCLUDED_FIELDS
from app.services.measurement_unit import MEASUREMENT_FIELDS, positive_decimal


def build_reference_measurements(
    records: Iterable[Mapping], category: str | None
) -> dict[str, Decimal]:
    """DB에서 분리된 기준점 계산. records는 category와 접미사 없는 치수 키를 가진다."""
    group = CATEGORY_GROUP.get(category)
    if group is None:
        return {}
    same_category = {field: [] for field in MEASUREMENT_FIELDS}
    same_group = {field: [] for field in MEASUREMENT_FIELDS}
    for record in records:
        other_category = record.get("category")
        if CATEGORY_GROUP.get(other_category) != group:
            continue
        excluded = CROSS_EXCLUDED_FIELDS.get(
            frozenset({category, other_category}), frozenset()
        )
        for field in MEASUREMENT_FIELDS:
            value = positive_decimal(record.get(field))
            if value is None:
                continue
            if other_category == category:
                same_category[field].append(value)
            elif field not in excluded:
                same_group[field].append(value)

    result = {}
    for field in MEASUREMENT_FIELDS:
        values = same_category[field] or same_group[field]
        if values:
            result[field] = median(values)
    return result
