import pytest
from geopy.exc import (
    GeocoderQuotaExceeded,
    GeocoderRateLimited,
    GeocoderServiceError,
    GeocoderTimedOut,
    GeocoderUnavailable,
)
from geopy.location import Location

import core.geocoding as geocoding
from core.geocoding import (
    AmbiguousBirthplaceError,
    Birthplace,
    BirthplaceLookupError,
    find_birthplaces,
    resolve_birthplace,
)


class _TimezoneFinder:
    def certain_timezone_at(self, *, lat, lng):
        if 65 <= lng <= 90:
            return "Asia/Kolkata"
        if lng < -100:
            return "America/Los_Angeles"
        if lat > 50 and abs(lng) < 2:
            return "Europe/London"
        return "America/Chicago"


def _location(
    city,
    state,
    country,
    latitude,
    longitude,
    *,
    osm_value="town",
):
    feature = {
        "type": "Feature",
        "properties": {
            "name": city,
            "state": state,
            "country": country,
            "countrycode": "in" if country == "India" else "us",
            "osm_key": "place",
            "osm_value": osm_value,
        },
        "geometry": {
            "type": "Point",
            "coordinates": [longitude, latitude],
        },
    }
    return Location(
        f"{city}, {state}, {country}",
        (latitude, longitude),
        raw=feature,
    )


@pytest.fixture
def geocoder(monkeypatch):
    geocoding._find_cached.cache_clear()
    monkeypatch.setattr(
        geocoding,
        "_timezone_finder",
        lambda: _TimezoneFinder(),
    )

    def set_results(locations):
        monkeypatch.setattr(
            geocoding,
            "_photon_lookup",
            lambda: lambda *_args, **_kwargs: locations,
        )
        geocoding._find_cached.cache_clear()

    return set_results


def test_find_birthplaces_filters_out_other_countries(geocoder):
    geocoder(
        [
            _location("Salem", "Tamil Nadu", "India", 11.66, 78.14),
            _location("Salem", "Oregon", "United States", 44.94, -123.03),
        ]
    )

    matches = find_birthplaces("Salem", "India")

    assert len(matches) == 1
    assert matches[0].city == "Salem"
    assert matches[0].state == "Tamil Nadu"
    assert matches[0].country == "India"
    assert matches[0].selection_label.startswith("Salem, Tamil Nadu, India")


def test_ambiguous_search_requires_user_selection(geocoder):
    geocoder(
        [
            _location("Salem", "Tamil Nadu", "India", 11.66, 78.14),
            _location("Salem", "Karnataka", "India", 12.30, 76.65),
        ]
    )

    matches = find_birthplaces("Salem", "India")

    assert len(matches) == 2
    with pytest.raises(AmbiguousBirthplaceError) as error:
        resolve_birthplace("Salem", "India")
    assert error.value.candidates == matches
    assert "Select the correct city" in str(error.value)


def test_non_settlement_features_do_not_match_a_city(geocoder):
    geocoder(
        [
            _location(
                "Palani",
                "Tamil Nadu",
                "India",
                10.4585,
                77.5202,
                osm_value="station",
            ),
            _location(
                "Palani",
                "Tamil Nadu",
                "India",
                10.4978,
                77.5004,
                osm_value="administrative",
            ),
            _location("Palani", "Tamil Nadu", "India", 10.4511, 77.5154),
        ]
    )

    matches = find_birthplaces("Palani")

    assert len(matches) == 1
    assert matches[0].latitude == 10.4511
    assert matches[0].longitude == 77.5154


def test_unique_match_resolves_coordinates_and_timezone(geocoder):
    geocoder(
        [_location("Coimbatore", "Tamil Nadu", "India", 11.01, 76.96)]
    )

    result = resolve_birthplace("Coimbatore", "India")

    assert result == Birthplace(
        "Coimbatore",
        "India",
        11.01,
        76.96,
        "Asia/Kolkata",
        "Tamil Nadu",
    )


@pytest.mark.parametrize(
    ("city", "state", "latitude", "longitude", "timezone_name"),
    [
        ("Palani", "Tamil Nadu", 10.45, 77.52, "Asia/Kolkata"),
        ("Coimbatore", "Tamil Nadu", 11.01, 76.96, "Asia/Kolkata"),
        ("Chennai", "Tamil Nadu", 13.08, 80.27, "Asia/Kolkata"),
        ("Salem", "Tamil Nadu", 11.66, 78.14, "Asia/Kolkata"),
        ("Madurai", "Tamil Nadu", 9.92, 78.12, "Asia/Kolkata"),
        ("Tiruppur", "Tamil Nadu", 11.11, 77.34, "Asia/Kolkata"),
        ("Mumbai", "Maharashtra", 19.07, 72.87, "Asia/Kolkata"),
        ("London", "England", 51.5074, -0.1278, "Europe/London"),
    ],
)
def test_city_only_search_resolves_named_cities(
    geocoder,
    city,
    state,
    latitude,
    longitude,
    timezone_name,
):
    country = "United Kingdom" if city == "London" else "India"
    geocoder([_location(city, state, country, latitude, longitude)])

    result = resolve_birthplace(city)

    assert result.city == city
    assert result.state == state
    assert result.country == country
    assert result.latitude == latitude
    assert result.longitude == longitude
    assert result.timezone_name == timezone_name


def test_selected_match_preserves_its_coordinates_and_timezone(geocoder):
    geocoder(
        [
            _location("Springfield", "Illinois", "United States", 39.78, -89.64),
            _location("Springfield", "Oregon", "United States", 44.05, -123.02),
        ]
    )
    selected = find_birthplaces("Springfield")[1]

    result = resolve_birthplace(
        "Springfield",
        selected=selected,
    )

    assert result is selected
    assert result.latitude == 44.05
    assert result.longitude == -123.02
    assert result.timezone_name == "America/Los_Angeles"


def test_no_matching_location_has_helpful_message(geocoder):
    geocoder([])

    with pytest.raises(BirthplaceLookupError, match="No matching city"):
        find_birthplaces("Missing City")


def test_invalid_or_mismatched_selection_is_rejected(geocoder):
    geocoder(
        [_location("Chennai", "Tamil Nadu", "India", 13.08, 80.27)]
    )

    with pytest.raises(BirthplaceLookupError, match="no longer matches"):
        resolve_birthplace(
            "Chennai",
            selected=Birthplace(
                "Chennai",
                "India",
                40.71,
                -74.00,
                "America/New_York",
                "New York",
            ),
        )


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (GeocoderTimedOut("timeout"), "timed out"),
        (GeocoderUnavailable("offline"), "internet connection"),
        (GeocoderRateLimited("slow down"), "rate-limiting"),
        (GeocoderQuotaExceeded("quota"), "request limit"),
        (GeocoderServiceError("service error"), "location service"),
    ],
)
def test_geocoder_failures_are_reported_helpfully(
    monkeypatch,
    error,
    message,
):
    geocoding._find_cached.cache_clear()

    def fail_lookup(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(
        geocoding,
        "_photon_lookup",
        lambda: fail_lookup,
    )
    geocoding._find_cached.cache_clear()

    with pytest.raises(BirthplaceLookupError, match=message):
        find_birthplaces("Palani")
    geocoding._find_cached.cache_clear()


def test_successful_city_searches_are_cached(geocoder, monkeypatch):
    location = _location("Palani", "Tamil Nadu", "India", 10.45, 77.52)
    calls = []

    def lookup(*_args, **_kwargs):
        calls.append(True)
        return [location]

    monkeypatch.setattr(geocoding, "_photon_lookup", lambda: lookup)
    geocoding._find_cached.cache_clear()

    candidates = find_birthplaces("Palani")
    resolve_birthplace("Palani", selected=candidates[0])
    find_birthplaces("Palani")

    assert len(calls) == 1


def test_city_only_lookup_uses_global_free_text_query(monkeypatch):
    calls = []
    location = _location(
        "Coimbatore",
        "Tamil Nadu",
        "India",
        11.01,
        76.96,
    )

    def lookup(query, **kwargs):
        calls.append((query, kwargs))
        return [location]

    monkeypatch.setattr(geocoding, "_photon_lookup", lambda: lookup)
    geocoding._find_cached.cache_clear()

    find_birthplaces("Coimbatore")

    assert calls[0][0] == "coimbatore"
    assert calls[0][1]["limit"] == 50
