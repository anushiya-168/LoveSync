"""Resolve user-entered birthplaces to coordinates and IANA timezones."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
from typing import Dict, Iterable, Optional, Tuple

from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import Photon
from geopy.location import Location
from geopy.exc import (
    GeocoderQuotaExceeded,
    GeocoderRateLimited,
    GeocoderTimedOut,
    GeocoderUnavailable,
    GeopyError,
)
from timezonefinder import TimezoneFinder


_SETTLEMENT_TYPES = frozenset(
    {"city", "town", "village", "hamlet", "locality"}
)


class BirthplaceLookupError(ValueError):
    """Raised when a birthplace cannot be resolved without guessing."""


class AmbiguousBirthplaceError(BirthplaceLookupError):
    """Raised when multiple verified locations need the user's selection."""

    def __init__(self, candidates: Tuple[Birthplace, ...]) -> None:
        self.candidates = candidates
        super().__init__(
            "This city name matches more than one location. Select the "
            "correct city, state or province, and country."
        )


@dataclass(frozen=True)
class Birthplace:
    """Verified birthplace coordinates and the corresponding IANA timezone."""

    city: str
    country: str
    latitude: float
    longitude: float
    timezone_name: str
    state: Optional[str] = None

    @property
    def selection_label(self) -> str:
        """Return a distinct UI label for choosing an exact geocoded place."""
        place = ", ".join(
            part for part in (self.city, self.state, self.country) if part
        )
        return (
            f"{place} — {self.latitude:.5f}, {self.longitude:.5f} "
            f"({self.timezone_name})"
        )


@lru_cache(maxsize=1)
def _photon_lookup() -> RateLimiter:
    """Create the rate-limited Photon client on the first lookup."""
    geocoder = Photon(
        user_agent="LoveSync/1.0 (birthplace timezone lookup)",
        timeout=10,
    )
    return RateLimiter(
        geocoder.geocode,
        min_delay_seconds=1,
        max_retries=0,
        swallow_exceptions=False,
    )


@lru_cache(maxsize=1)
def _timezone_finder() -> TimezoneFinder:
    """Reuse the local timezone polygon index across birthplace lookups."""
    return TimezoneFinder()


def _normalize(value: str) -> str:
    return " ".join(value.casefold().split())


def _location_matches(
    location: Location,
    city: str,
    country: Optional[str],
) -> bool:
    properties = _location_properties(location)
    if properties is None:
        return False

    place_type = properties.get("osm_value")
    if not isinstance(place_type, str) or place_type.casefold() not in (
        _SETTLEMENT_TYPES
    ):
        return False

    city_parts = {_normalize(part) for part in city.split(",") if part.strip()}
    city_matches = any(
        isinstance(properties.get(key), str)
        and _normalize(properties[key]) in city_parts
        for key in ("name", "city")
    )
    state_name = properties.get("state")
    if isinstance(state_name, str) and len(city_parts) > 1:
        city_matches = city_matches and _normalize(state_name) in city_parts
    country_name = properties.get("country")
    country_code = properties.get("countrycode")
    country_matches = country is None or (
        isinstance(country_name, str)
        and _normalize(country_name) == _normalize(country)
    ) or (
        country is not None
        and isinstance(country_code, str)
        and _normalize(country_code) == _normalize(country)
    )
    return city_matches and country_matches


def _location_properties(location: Location) -> Optional[Dict[str, object]]:
    """Read Photon feature properties from a geopy location."""
    raw = location.raw
    if not isinstance(raw, dict):
        return None
    properties = raw.get("properties")
    return properties if isinstance(properties, dict) else None


def _unique_locations(
    locations: Iterable[Location],
) -> Tuple[Location, ...]:
    unique: Dict[Tuple[float, float], Location] = {}
    for location in locations:
        try:
            latitude = float(location.latitude)
            longitude = float(location.longitude)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(latitude) or not math.isfinite(longitude):
            continue
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            continue
        unique.setdefault((latitude, longitude), location)
    return tuple(unique.values())


def _matching_city(
    properties: Dict[str, object],
    city: str,
) -> Optional[str]:
    """Return the matching settlement name from Photon properties."""
    city_parts = {_normalize(part) for part in city.split(",") if part.strip()}
    for key in ("name", "city"):
        name = properties.get(key)
        if isinstance(name, str) and _normalize(name) in city_parts:
            return name
    return None


def _state_province(properties: Dict[str, object]) -> Optional[str]:
    for key in ("state", "province", "region"):
        value = properties.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None


@lru_cache(maxsize=256)
def _find_cached(
    city: str,
    country: Optional[str],
) -> Tuple[Birthplace, ...]:
    try:
        locations = _photon_lookup()(
            city,
            exactly_one=False,
            limit=50,
            language="en",
        )
    except GeocoderTimedOut as exc:
        raise BirthplaceLookupError(
            "City lookup timed out. Check your internet connection and try "
            "again."
        ) from exc
    except GeocoderUnavailable as exc:
        raise BirthplaceLookupError(
            "City lookup is temporarily unavailable. Check your internet "
            "connection and try again."
        ) from exc
    except GeocoderRateLimited as exc:
        raise BirthplaceLookupError(
            "The city lookup service is rate-limiting requests. Wait a moment "
            "and try again."
        ) from exc
    except GeocoderQuotaExceeded as exc:
        raise BirthplaceLookupError(
            "The city lookup service has reached its request limit. Try again "
            "later."
        ) from exc
    except GeopyError as exc:
        raise BirthplaceLookupError(
            "The location service could not complete the city search. "
            "Please try again later."
        ) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise BirthplaceLookupError(
            "The location service returned invalid city data. Please try "
            "again later."
        ) from exc

    if not locations:
        raise BirthplaceLookupError(
            f"No matching city was found for '{city}'. Check the spelling "
            "or try a nearby larger city."
        )
    if isinstance(locations, Location):
        locations = [locations]

    matches = [
        location
        for location in locations
        if _location_matches(location, city, country)
    ]
    unique_locations = _unique_locations(matches)
    if not unique_locations:
        raise BirthplaceLookupError(
            f"No verified location matched '{city}'. Check the spelling or "
            "try a nearby larger city."
        )

    candidates = []
    for location in unique_locations:
        properties = _location_properties(location)
        if properties is None:
            continue
        matched_city = _matching_city(properties, city)
        country_name = properties.get("country")
        if matched_city is None or not isinstance(country_name, str):
            continue
        latitude = float(location.latitude)
        longitude = float(location.longitude)
        timezone_name = _timezone_finder().certain_timezone_at(
            lat=latitude,
            lng=longitude,
        )
        if not timezone_name:
            raise BirthplaceLookupError(
                "A timezone could not be determined for one of the matching "
                "places. Add a more specific locality and try again."
            )
        candidates.append(
            Birthplace(
                city=matched_city,
                country=country_name,
                latitude=latitude,
                longitude=longitude,
                timezone_name=timezone_name,
                state=_state_province(properties),
            )
        )
    if not candidates:
        raise BirthplaceLookupError(
            f"No verified location matched '{city}'. Check the spelling or "
            "try a nearby larger city."
        )
    return tuple(candidates)


def find_birthplaces(
    city: str,
    country: Optional[str] = None,
) -> Tuple[Birthplace, ...]:
    """Return every verified match for a city-only or city/country search."""
    if not isinstance(city, str) or not city.strip():
        raise BirthplaceLookupError("Enter a birth city.")
    if country is not None and not isinstance(country, str):
        raise BirthplaceLookupError("The optional country must be text.")
    normalized_city = _normalize(city)
    normalized_country = (
        _normalize(country) if country and country.strip() else None
    )
    return _find_cached(normalized_city, normalized_country)


def resolve_birthplace(
    city: str,
    country: Optional[str] = None,
    *,
    selected: Optional[Birthplace] = None,
) -> Birthplace:
    """Resolve a city, requiring explicit selection when it is ambiguous.

    Successful lookup candidates are cached in-process. Photon is
    user-triggered, rate-limited, and the first result is never selected
    implicitly.
    """
    candidates = find_birthplaces(city, country)
    if selected is not None:
        if not isinstance(selected, Birthplace):
            raise TypeError("Selected birthplace must be a Birthplace.")
        if selected not in candidates:
            raise BirthplaceLookupError(
                "The selected location no longer matches the search. "
                "Choose a location from the current results."
            )
        return selected
    if len(candidates) == 1:
        return candidates[0]
    raise AmbiguousBirthplaceError(candidates)
