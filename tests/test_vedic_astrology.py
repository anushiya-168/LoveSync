from datetime import date, datetime, time, timedelta, timezone

import pytest

from core.vedic_astrology import (
    MAX_BIRTH_DATE,
    MIN_BIRTH_DATE,
    RASI_NAMES,
    BirthDetailsError,
    calculate_birth_chart,
    calculate_janma_rasi,
    calculate_rasis_for_local_date,
    rasi_from_sidereal_longitude,
    validate_birth_date,
)


@pytest.mark.parametrize(
    ("longitude", "expected"),
    [
        (0.0, "Mesham"),
        (29.999999, "Mesham"),
        (30.0, "Rishabam"),
        (59.999999, "Rishabam"),
        (60.0, "Mithunam"),
        (90.0, "Kadagam"),
        (120.0, "Simmam"),
        (150.0, "Kanni"),
        (180.0, "Thulam"),
        (210.0, "Viruchigam"),
        (240.0, "Dhanusu"),
        (270.0, "Magaram"),
        (300.0, "Kumbam"),
        (330.0, "Meenam"),
        (359.999999, "Meenam"),
        (360.0, "Mesham"),
        (-0.000001, "Meenam"),
    ],
)
def test_rasi_boundaries_use_half_open_30_degree_ranges(longitude, expected):
    assert rasi_from_sidereal_longitude(longitude) == expected


def test_all_twelve_required_rasis_are_supported():
    assert len(RASI_NAMES) == 12
    assert tuple(
        rasi_from_sidereal_longitude(index * 30)
        for index in range(12)
    ) == RASI_NAMES


def test_verified_moon_position_uses_lahiri_sidereal_longitude():
    result = calculate_janma_rasi(
        date(2000, 1, 1),
        time(12, 0, 0),
        "UTC",
    )

    assert result.utc_datetime == datetime(
        2000, 1, 1, 12, 0, tzinfo=timezone.utc
    )
    assert result.sidereal_longitude == pytest.approx(
        199.46665886844283,
        abs=1e-8,
    )
    assert result.ayanamsa_degrees == pytest.approx(
        23.857092353708822,
        abs=1e-8,
    )
    assert result.janma_rasi == "Thulam"


def test_different_local_times_for_same_utc_instant_match():
    utc_result = calculate_janma_rasi(
        date(2024, 1, 1),
        time(12, 0),
        "UTC",
    )
    kolkata_result = calculate_janma_rasi(
        date(2024, 1, 1),
        time(17, 30),
        "Asia/Kolkata",
    )

    assert utc_result.utc_datetime == kolkata_result.utc_datetime
    assert utc_result.sidereal_longitude == pytest.approx(
        kolkata_result.sidereal_longitude,
        abs=1e-8,
    )


def test_unknown_time_returns_all_rasis_for_the_local_date():
    assert calculate_rasis_for_local_date(
        date(2024, 1, 1),
        "Asia/Kolkata",
    ) == ("Simmam",)
    assert calculate_rasis_for_local_date(
        date(2024, 1, 2),
        "Asia/Kolkata",
    ) == ("Simmam", "Kanni")


def test_unknown_time_chart_is_date_based_or_uncertain(monkeypatch):
    from core import vedic_astrology
    from core.geocoding import Birthplace

    monkeypatch.setattr(
        vedic_astrology,
        "resolve_birthplace",
        lambda city, country, *, selected=None: selected
        or Birthplace(city, country, 13.08, 80.27, "Asia/Kolkata"),
    )

    stable = calculate_birth_chart(
        date(2024, 1, 1), None, "Chennai", "India"
    )
    crossing = calculate_birth_chart(
        date(2024, 1, 2), None, "Chennai", "India"
    )

    assert stable.source == "date_based"
    assert stable.janma_rasi == "Simmam"
    assert stable.birth_time is None
    assert crossing.source == "uncertain"
    assert crossing.janma_rasi is None
    assert crossing.possible_rasis == ("Simmam", "Kanni")


def test_known_rasi_can_be_selected_manually(monkeypatch):
    from core import vedic_astrology
    from core.geocoding import Birthplace

    monkeypatch.setattr(
        vedic_astrology,
        "resolve_birthplace",
        lambda city, country, *, selected=None: selected
        or Birthplace(city, country, 13.08, 80.27, "Asia/Kolkata"),
    )

    chart = calculate_birth_chart(
        date(2024, 1, 2),
        None,
        "Chennai",
        "India",
        known_rasi="Meenam",
    )

    assert chart.source == "manual"
    assert chart.janma_rasi == "Meenam"
    assert chart.possible_rasis == ("Meenam",)
    assert chart.moon_position is None


def test_exact_time_chart_retains_exact_calculation_source(monkeypatch):
    from core import vedic_astrology
    from core.geocoding import Birthplace

    monkeypatch.setattr(
        vedic_astrology,
        "resolve_birthplace",
        lambda city, country, *, selected=None: selected
        or Birthplace(city, country, 13.08, 80.27, "Asia/Kolkata"),
    )

    chart = calculate_birth_chart(
        date(2000, 1, 1),
        time(17, 30),
        "Chennai",
        "India",
    )

    assert chart.source == "exact"
    assert chart.janma_rasi == "Thulam"
    assert chart.moon_position is not None


def test_selected_birthplace_is_used_by_the_birth_chart(monkeypatch):
    from core import vedic_astrology
    from core.geocoding import Birthplace

    selected = Birthplace(
        "Salem",
        "India",
        11.66,
        78.14,
        "Asia/Kolkata",
        "Tamil Nadu",
    )
    seen = {}

    def resolve(city, country, *, selected=None):
        seen["selection"] = selected
        return selected

    monkeypatch.setattr(vedic_astrology, "resolve_birthplace", resolve)

    chart = calculate_birth_chart(
        date(2000, 1, 1),
        None,
        "Salem",
        "India",
        known_rasi="Mesham",
        selected_birthplace=selected,
    )

    assert seen["selection"] is selected
    assert chart.birthplace is selected


def test_ambiguous_daylight_saving_time_requires_an_occurrence():
    with pytest.raises(BirthDetailsError, match="occurred twice"):
        calculate_janma_rasi(
            date(2024, 11, 3),
            time(1, 30),
            "America/New_York",
        )

    first = calculate_janma_rasi(
        date(2024, 11, 3),
        time(1, 30),
        "America/New_York",
        fold=0,
    )
    second = calculate_janma_rasi(
        date(2024, 11, 3),
        time(1, 30),
        "America/New_York",
        fold=1,
    )

    assert second.utc_datetime - first.utc_datetime == timedelta(hours=1)


def test_nonexistent_daylight_saving_time_is_rejected():
    with pytest.raises(BirthDetailsError, match="did not exist"):
        calculate_janma_rasi(
            date(2024, 3, 10),
            time(2, 30),
            "America/New_York",
        )


@pytest.mark.parametrize(
    ("birth_date", "error"),
    [
        (date(1949, 12, 31), BirthDetailsError),
        (date(2027, 1, 1), BirthDetailsError),
        (date.today() + timedelta(days=1), BirthDetailsError),
        (None, TypeError),
    ],
)
def test_invalid_birth_dates_are_rejected(birth_date, error):
    with pytest.raises(error):
        validate_birth_date(birth_date)


def test_supported_birth_date_range_includes_start_and_non_future_end():
    assert validate_birth_date(MIN_BIRTH_DATE) == MIN_BIRTH_DATE
    assert MAX_BIRTH_DATE == date(2026, 12, 31)
    latest_valid_date = min(MAX_BIRTH_DATE, date.today())
    assert validate_birth_date(latest_valid_date) == latest_valid_date


@pytest.mark.parametrize(
    ("birth_time", "timezone_name", "fold", "error"),
    [
        (None, "UTC", None, TypeError),
        (time(12, 0), "", None, BirthDetailsError),
        (time(12, 0), "Not/AZone", None, BirthDetailsError),
        (time(12, 0), "UTC", 2, ValueError),
    ],
)
def test_missing_or_invalid_time_and_timezone_are_rejected(
    birth_time,
    timezone_name,
    fold,
    error,
):
    with pytest.raises(error):
        calculate_janma_rasi(
            date(2000, 1, 1),
            birth_time,
            timezone_name,
            fold=fold,
        )


@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), True, "30"])
def test_invalid_sidereal_longitudes_are_rejected(invalid):
    with pytest.raises((TypeError, ValueError)):
        rasi_from_sidereal_longitude(invalid)
