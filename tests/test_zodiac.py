from datetime import date, datetime, timedelta

import pytest

from core.zodiac import (
    ZodiacCompatibilityResult,
    ZodiacMatcher,
    ZodiacSign,
)


@pytest.mark.parametrize(
    ("birth_date", "expected"),
    [
        (date(2024, 3, 21), "Aries"),
        (date(2024, 4, 19), "Aries"),
        (date(2024, 4, 20), "Taurus"),
        (date(2024, 5, 21), "Gemini"),
        (date(2024, 6, 21), "Cancer"),
        (date(2024, 7, 23), "Leo"),
        (date(2024, 8, 23), "Virgo"),
        (date(2024, 9, 23), "Libra"),
        (date(2024, 10, 23), "Scorpio"),
        (date(2024, 11, 22), "Sagittarius"),
        (date(2024, 12, 22), "Capricorn"),
        (date(2024, 1, 20), "Aquarius"),
        (date(2024, 2, 19), "Pisces"),
    ],
)
def test_zodiac_boundary_dates(birth_date, expected):
    sign = ZodiacMatcher.get_sign(birth_date)

    assert isinstance(sign, ZodiacSign)
    assert sign.name == expected


def test_all_signs_include_elements_and_modalities():
    assert len(ZodiacMatcher.SIGNS) == 12
    assert {sign.element for sign in ZodiacMatcher.SIGNS} == set(
        ZodiacMatcher.ELEMENTS
    )
    assert {sign.modality for sign in ZodiacMatcher.SIGNS} == set(
        ZodiacMatcher.MODALITIES
    )
    assert len({sign.name for sign in ZodiacMatcher.SIGNS}) == 12


def test_iso_string_and_datetime_are_supported():
    from_string = ZodiacMatcher.get_sign("2024-05-20")
    from_datetime = ZodiacMatcher.get_sign(
        datetime(2024, 5, 20, 12, 30)
    )

    assert from_string.name == "Taurus"
    assert from_datetime.name == "Taurus"


def test_score_is_deterministic_and_order_independent():
    first = date(1990, 3, 21)
    second = date(1992, 7, 23)

    forward = ZodiacMatcher.calculate_score(first, second)
    reverse = ZodiacMatcher.calculate_score(second, first)

    assert forward == reverse
    assert forward == ZodiacMatcher.calculate_score(first, second)
    assert 0 <= forward <= 100


def test_complete_result():
    result = ZodiacMatcher.calculate_compatibility(
        date(1990, 3, 21),
        date(1992, 7, 23),
    )

    assert isinstance(result, ZodiacCompatibilityResult)
    assert result.sign1 == "Aries"
    assert result.sign2 == "Leo"
    assert result.element1 == "Fire"
    assert result.element2 == "Fire"
    assert 0 <= result.score <= 100
    assert "entertainment" in result.explanation
    assert result.strengths
    assert result.challenges
    assert result["sign1"] == "Aries"


def test_elemental_harmony_and_difference():
    fire_air = ZodiacMatcher.calculate_score(
        date(1990, 3, 21),
        date(1990, 5, 21),
    )
    fire_water = ZodiacMatcher.calculate_score(
        date(1990, 3, 21),
        date(1990, 6, 21),
    )

    assert fire_air > fire_water


@pytest.mark.parametrize(
    "invalid",
    [
        "2024/01/20",
        "not-a-date",
        "2024-13-01",
        "",
    ],
)
def test_invalid_date_strings_raise_value_error(invalid):
    with pytest.raises(ValueError):
        ZodiacMatcher.get_sign(invalid)


@pytest.mark.parametrize("invalid", [None, 123, [], {}])
def test_invalid_date_types_raise_type_error(invalid):
    with pytest.raises(TypeError):
        ZodiacMatcher.get_sign(invalid)


def test_future_birth_dates_are_rejected():
    future = date.today() + timedelta(days=1)

    with pytest.raises(ValueError, match="future"):
        ZodiacMatcher.get_sign(future)


def test_sign_name_lookup():
    matcher = ZodiacMatcher()

    assert matcher.get_sign_by_name(" leo ").name == "Leo"
    with pytest.raises(ValueError):
        matcher.get_sign_by_name("Ophiuchus")
    with pytest.raises(TypeError):
        matcher.get_sign_by_name("")
