from decimal import Decimal
from math import exp, log, sqrt

import pytest

from app.core.categories import CATEGORIES
from app.services.measurement_unit import (
    DEFAULT_REFERENCE_CM, MIN_SCORE_GAP,
    UnitInferenceError, infer_input_unit, normalize_measurements,
)
from app.services.measurement_reference import build_reference_measurements


def test_real_case_with_sleeve_width():
    values = dict(total_length=56, shoulder=33, chest=35, sleeve=7)
    normalized, resolution = normalize_measurements(values, "unknown", "긴팔상의")
    assert resolution.resolved_unit == "cm"
    assert resolution.inferred is True
    assert normalized["sleeve"] is None
    assert len(resolution.notes) == 1
    assert "소매 7cm" in resolution.notes[0]


def test_inch_shirt():
    values = dict(total_length=27.6, shoulder=18.5, chest=21.7, sleeve=23.6)
    assert infer_input_unit(values, "긴팔상의") == "inch"


@pytest.mark.parametrize("category", CATEGORIES)
@pytest.mark.parametrize("scale", [0.8, 1, 1.2])
@pytest.mark.parametrize("unit", ["cm", "inch"])
def test_defaults_and_twenty_percent_size_variation(category, scale, unit):
    values = {
        field: Decimal(str(value)) * Decimal(str(scale)) / (
            Decimal("2.54") if unit == "inch" else 1
        )
        for field, value in DEFAULT_REFERENCE_CM[category].items()
    }
    assert infer_input_unit(values, category) == unit


@pytest.mark.parametrize("reference_scale", [0.8, 1.2])
@pytest.mark.parametrize("unit", ["cm", "inch"])
def test_reference_twenty_percent_error(reference_scale, unit):
    baseline = DEFAULT_REFERENCE_CM["긴팔상의"]
    reference = {key: value * reference_scale for key, value in baseline.items()}
    values = {key: value / (2.54 if unit == "inch" else 1) for key, value in baseline.items()}
    assert infer_input_unit(values, "긴팔상의", reference) == unit


def test_personalized_oversized_reference():
    reference = dict(total_length=75, shoulder=55, chest=62, sleeve=60)
    values = dict(total_length=78, shoulder=58, chest=65, sleeve=58)
    assert infer_input_unit(values, "긴팔상의", reference) == "cm"


def test_partial_reference_falls_back_per_field():
    assert infer_input_unit(
        dict(total_length=75, shoulder=38, chest=47),
        "긴팔상의", {"total_length": 75},
    ) == "cm"


def test_reference_changes_decision():
    values = dict(total_length=36, shoulder=23)
    assert infer_input_unit(values, "긴팔상의") is None
    assert infer_input_unit(values, "긴팔상의", dict(total_length=36, shoulder=23)) == "cm"


@pytest.mark.parametrize("category", CATEGORIES)
def test_geometric_midpoint_is_ambiguous(category):
    values = {field: value / sqrt(2.54) for field, value in DEFAULT_REFERENCE_CM[category].items()}
    assert infer_input_unit(values, category) is None
    with pytest.raises(UnitInferenceError):
        normalize_measurements(values, "unknown", category)


@pytest.mark.parametrize("gap,expected", [(MIN_SCORE_GAP - 0.01, None), (MIN_SCORE_GAP + 0.01, "cm")])
def test_normalized_score_gap_threshold(gap, expected):
    ratio = exp((gap - log(2.54)) / 2)
    values = {field: value * ratio for field, value in DEFAULT_REFERENCE_CM["긴팔상의"].items()}
    assert infer_input_unit(values, "긴팔상의") == expected


@pytest.mark.parametrize("values", [{}, {"total_length": None}, {"total_length": 56}, {"sleeve": 7}])
def test_insufficient_measurements(values):
    assert infer_input_unit(values, "긴팔상의") is None


def test_two_valid_fields_with_other_fields_missing():
    assert infer_input_unit(dict(total_length=56, shoulder=33, chest=None), "긴팔상의") == "cm"


@pytest.mark.parametrize("invalid", [None, 0, -3, "bad", "NaN", "Infinity", float("inf")])
def test_invalid_values_are_skipped(invalid):
    assert infer_input_unit(dict(total_length=56, shoulder=33, sleeve=invalid), "긴팔상의") == "cm"
    assert infer_input_unit(dict(total_length=invalid, shoulder=invalid), "긴팔상의") is None


@pytest.mark.parametrize("category", [None, "상의", "", "미등록"])
def test_unsupported_category(category):
    assert infer_input_unit(dict(total_length=56, shoulder=33), category) is None


def test_invalid_reference_uses_defaults():
    assert infer_input_unit(dict(total_length=56, shoulder=33), "긴팔상의", {"total_length": 0, "shoulder": "bad"}) == "cm"


def test_normalize_explicit_cm_keeps_values_in_cm():
    normalized, resolution = normalize_measurements({"total_length": Decimal("70.2"), "shoulder": None}, "cm", "긴팔상의")
    assert normalized == {"total_length": Decimal("70.2"), "shoulder": None}
    assert resolution.resolved_unit == "cm"
    assert resolution.inferred is False


def test_normalize_explicit_inch_converts_to_cm():
    normalized, resolution = normalize_measurements({"total_length": Decimal("27.6"), "shoulder": Decimal("17.7")}, "inch", "긴팔상의")
    assert normalized == {"total_length": Decimal("70.1"), "shoulder": Decimal("45.0")}
    assert resolution.resolved_unit == "inch"
    assert resolution.inferred is False


def test_normalize_unknown_inch_and_reference_forwarding():
    normalized, resolution = normalize_measurements(
        dict(total_length=30, shoulder=20), "unknown", "긴팔상의",
        dict(total_length=76.2, shoulder=50.8),
    )
    assert normalized == {"total_length": Decimal("76.2"), "shoulder": Decimal("50.8")}
    assert resolution.resolved_unit == "inch"
    assert resolution.inferred is True


def test_reference_medians_prioritize_same_category_per_field():
    records = [
        dict(category="긴팔상의", total_length=60, shoulder=36),
        dict(category="긴팔상의", total_length=64, shoulder=40),
        dict(category="반팔상의", total_length=90, chest=48, sleeve=18),
        dict(category="아우터", total_length=100, chest=200),
    ]
    assert build_reference_measurements(records, "긴팔상의") == {
        "total_length": Decimal("62"), "shoulder": Decimal("38"), "chest": Decimal("48"),
    }


@pytest.mark.parametrize("target,source,excluded", [
    ("반팔상의", "긴팔상의", "sleeve"), ("긴팔상의", "반팔상의", "sleeve"),
    ("바지", "치마", "total_length"), ("치마", "바지", "total_length"),
])
def test_cross_exclusions_do_not_pollute_reference(target, source, excluded):
    record = dict(category=source, total_length=98, shoulder=38, sleeve=58, waist=35)
    reference = build_reference_measurements([record], target)
    assert excluded not in reference
    shared = "shoulder" if excluded == "sleeve" else "waist"
    assert reference[shared] == Decimal(str(record[shared]))


def test_short_sleeve_inference_uses_default_sleeve_after_group_fallback():
    reference = build_reference_measurements([dict(category="긴팔상의", sleeve=58)], "반팔상의")
    assert reference == {}
    assert infer_input_unit(dict(total_length=58, sleeve=18), "반팔상의", reference) == "cm"


def test_medians_ignore_invalid_values_and_recompute():
    records = [dict(category="긴팔상의", chest=value) for value in [40, 50, 60, None, 0, -1, "NaN", "bad"]]
    assert build_reference_measurements(records, "긴팔상의")["chest"] == Decimal("50")
    assert build_reference_measurements(records[1:], "긴팔상의")["chest"] == Decimal("55")


def test_empty_or_unsupported_reference_category():
    assert build_reference_measurements([], "긴팔상의") == {}
    assert build_reference_measurements([dict(category="상의", chest=40)], "긴팔상의") == {}
    assert build_reference_measurements([], None) == {}


@pytest.mark.parametrize("category,field,value,expected", [
    ("긴팔상의", "chest", "108", "54.0"),
    ("바지", "waist", "72", "36.0"),
    ("바지", "hip", "94", "47.0"),
])
def test_check_circumference_on_explicit_cm(category, field, value, expected):
    normalized, resolution = normalize_measurements({field: Decimal(value)}, "cm", category)
    assert normalized[field] == Decimal(expected)
    assert len(resolution.notes) == 1
    assert "둘레로 보여 단면" in resolution.notes[0]
    assert resolution.inferred is False


def test_short_sleeve_20_is_kept():
    normalized, resolution = normalize_measurements({"sleeve": Decimal("20")}, "cm", "반팔상의")
    assert normalized["sleeve"] == Decimal("20.0")
    assert resolution.notes == ()


def test_personal_sleeve_reference_is_used_for_checking():
    normalized, resolution = normalize_measurements(
        {"sleeve": Decimal("20")}, "cm", "긴팔상의", {"sleeve": Decimal("61")}
    )
    assert normalized["sleeve"] is None
    assert len(resolution.notes) == 1
    assert "기준 61cm" in resolution.notes[0]


@pytest.mark.parametrize("category", CATEGORIES)
def test_normal_measurements_have_no_notes(category):
    normalized, resolution = normalize_measurements(DEFAULT_REFERENCE_CM[category], "cm", category)
    assert resolution.notes == ()
    assert all(value is not None for value in normalized.values())


def test_outlier_length_warns_without_changing_value():
    normalized, resolution = normalize_measurements({"total_length": Decimal("150")}, "cm", "긴팔상의")
    assert normalized["total_length"] == Decimal("150.0")
    assert resolution.notes == ("총장 150cm는 일반적인 범위를 크게 벗어나요.",)


def test_explicit_inch_is_checked_after_cm_conversion():
    normalized, resolution = normalize_measurements(
        {"chest": Decimal("108") / Decimal("2.54"), "sleeve": Decimal("7") / Decimal("2.54")},
        "inch", "긴팔상의",
    )
    assert normalized == {"chest": Decimal("54.0"), "sleeve": None}
    assert len(resolution.notes) == 2
    assert "가슴 108cm" in resolution.notes[0]
    assert "소매 7cm" in resolution.notes[1]
    assert resolution.resolved_unit == "inch"
    assert resolution.inferred is False


def test_none_measurements_are_kept_without_notes():
    normalized, resolution = normalize_measurements({field: None for field in DEFAULT_REFERENCE_CM["긴팔상의"]}, "cm", "긴팔상의")
    assert all(value is None for value in normalized.values())
    assert resolution.notes == ()


@pytest.mark.parametrize("ratio,expected,note_fragment", [
    ("1.6", "37.6", "둘레"), ("2.4", "56.4", "둘레"),
    ("1.59", "74.73", None), ("2.41", "113.27", "크게 벗어나"),
])
def test_circumference_boundaries_and_rule_priority(ratio, expected, note_fragment):
    from app.services.measurement_unit import check_fields
    values = {"chest": Decimal("47") * Decimal(ratio)}
    corrected, notes = check_fields(values, "긴팔상의")
    assert corrected["chest"] == Decimal(expected)
    if note_fragment is None:
        assert notes == []
    else:
        assert len(notes) == 1
        assert note_fragment in notes[0]
    assert values["chest"] == Decimal("47") * Decimal(ratio)


@pytest.mark.parametrize("value,excluded,warned", [
    ("23.1", True, True), ("23.2", False, True),
    ("29", False, False), ("116", False, False), ("116.1", False, True),
])
def test_sleeve_and_general_warning_boundaries(value, excluded, warned):
    from app.services.measurement_unit import check_fields
    corrected, notes = check_fields({"sleeve": Decimal(value)}, "긴팔상의")
    assert (corrected["sleeve"] is None) is excluded
    assert bool(notes) is warned


def test_shared_reference_fallback_and_no_baseline():
    from app.services.measurement_unit import check_fields, get_field_reference
    assert get_field_reference("sleeve", "긴팔상의", {"sleeve": 61}) == Decimal("61")
    assert get_field_reference("sleeve", "긴팔상의", {"sleeve": 0}) == Decimal("58")
    assert get_field_reference("waist", "긴팔상의") is None
    assert check_fields({"waist": Decimal("108")}, "긴팔상의") == ({"waist": Decimal("108")}, [])
    assert check_fields({"chest": Decimal("108")}, None) == ({"chest": Decimal("108")}, [])


def test_resolution_notes_serialize_as_list_with_independent_default():
    from app.schemas.measurement import UnitResolutionResponse
    from app.services.measurement_unit import UnitResolution
    assert UnitResolution("cm", "cm", False).notes == ()
    _, resolution = normalize_measurements({"sleeve": Decimal("7")}, "cm", "긴팔상의")
    response = UnitResolutionResponse(
        input_unit=resolution.input_unit, resolved_unit=resolution.resolved_unit,
        inferred=resolution.inferred, notes=list(resolution.notes),
    )
    assert response.model_dump()["notes"] == list(resolution.notes)
    first = UnitResolutionResponse(input_unit="cm", resolved_unit="cm", inferred=False)
    second = UnitResolutionResponse(input_unit="cm", resolved_unit="cm", inferred=False)
    first.notes.append("테스트")
    assert second.notes == []


def test_readme_gif_scenario_inch_shirt_conversion():
    """README GIF 시나리오: 기준값 변경 후에도 시연의 판별·변환 결과를 지킨다."""
    values, resolution = normalize_measurements(
        {"total_length": Decimal("27.6"), "shoulder": Decimal("18.5"),
         "chest": Decimal("21.7"), "sleeve": Decimal("23.6")},
        "unknown", "긴팔상의", reference=None,
    )
    assert resolution.resolved_unit == "inch"
    assert resolution.inferred is True
    assert values == {
        "total_length": Decimal("70.1"), "shoulder": Decimal("47.0"),
        "chest": Decimal("55.1"), "sleeve": Decimal("59.9"),
    }
    assert resolution.notes == ()


@pytest.mark.parametrize("reference_chest,input_chest,expected,converted", [
    ("35", "100", "50.0", True),
    ("35", "70", "70.0", False),
    ("60", "120", "60.0", True),
])
def test_circumference_uses_larger_personal_or_default_reference(
    reference_chest, input_chest, expected, converted,
):
    normalized, resolution = normalize_measurements(
        {"chest": Decimal(input_chest)}, "cm", "긴팔상의",
        reference={"chest": Decimal(reference_chest)},
    )
    assert normalized["chest"] == Decimal(expected)
    circumference_notes = [note for note in resolution.notes if "둘레로 보여 단면" in note]
    assert len(circumference_notes) == (1 if converted else 0)
    if converted:
        assert f"단면 {Decimal(expected).normalize():f}cm로 환산했어요." in circumference_notes[0]
