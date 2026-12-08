"""Lahiri sidereal Moon positions and Vedic Janma Rasi calculations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import math
from threading import Lock
from typing import Dict, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import swisseph3 as swe

from core.geocoding import Birthplace, resolve_birthplace


MIN_BIRTH_DATE = date(1950, 1, 1)
MAX_BIRTH_DATE = date(2026, 12, 31)
RASI_NAMES: Tuple[str, ...] = (
    "Mesham",
    "Rishabam",
    "Mithunam",
    "Kadagam",
    "Simmam",
    "Kanni",
    "Thulam",
    "Viruchigam",
    "Dhanusu",
    "Magaram",
    "Kumbam",
    "Meenam",
)

_EPHEMERIS_LOCK = Lock()


class BirthDetailsError(ValueError):
    """Raised when required birth details are invalid or cannot be resolved."""


@dataclass(frozen=True)
class MoonPosition:
    """The UTC instant and Lahiri sidereal position of the geocentric Moon."""

    utc_datetime: datetime
    sidereal_longitude: float
    ayanamsa_degrees: float
    janma_rasi: str

    def to_dict(self) -> Dict[str, object]:
        return {
            "utc_datetime": self.utc_datetime.isoformat(),
            "sidereal_longitude": self.sidereal_longitude,
            "ayanamsa_degrees": self.ayanamsa_degrees,
            "janma_rasi": self.janma_rasi,
        }


@dataclass(frozen=True)
class BirthChart:
    """Resolved birth details and a confirmed or possible Janma Rasi."""

    birth_date: date
    birth_time: Optional[time]
    birthplace: Birthplace
    moon_position: Optional[MoonPosition]
    janma_rasi: Optional[str]
    possible_rasis: Tuple[str, ...]
    source: str

    @property
    def is_confirmed(self) -> bool:
        return self.janma_rasi is not None

    def to_dict(self) -> Dict[str, object]:
        return {
            "birth_date": self.birth_date.isoformat(),
            "birth_time": (
                self.birth_time.isoformat()
                if self.birth_time is not None
                else None
            ),
            "city": self.birthplace.city,
            "country": self.birthplace.country,
            "latitude": self.birthplace.latitude,
            "longitude": self.birthplace.longitude,
            "timezone_name": self.birthplace.timezone_name,
            "janma_rasi": self.janma_rasi,
            "possible_rasis": list(self.possible_rasis),
            "source": self.source,
            "moon_position": (
                self.moon_position.to_dict()
                if self.moon_position is not None
                else None
            ),
        }


@dataclass(frozen=True)
class JanmaRasiComparison:
    """Two confirmed or possible Janma Rasis, without a porutham score."""

    first: BirthChart
    second: BirthChart

    def to_dict(self) -> Dict[str, object]:
        return {
            "first": self.first.to_dict(),
            "second": self.second.to_dict(),
            "limitation": (
                "No traditional Vedic porutham score or full Kundali match "
                "is provided."
            ),
        }


def validate_birth_date(birth_date: date) -> date:
    """Validate the supported DOB range and reject future dates."""
    if isinstance(birth_date, datetime) or not isinstance(birth_date, date):
        raise TypeError("Date of birth must be a date.")
    if birth_date < MIN_BIRTH_DATE:
        raise BirthDetailsError("Date of birth cannot be before 1950-01-01.")
    if birth_date > MAX_BIRTH_DATE:
        raise BirthDetailsError("Date of birth cannot be after 2026-12-31.")
    if birth_date > date.today():
        raise BirthDetailsError("Date of birth cannot be in the future.")
    return birth_date


def _utc_datetime_for_birth(
    birth_date: date,
    birth_time: time,
    timezone_name: str,
    fold: Optional[int],
) -> datetime:
    if not isinstance(birth_time, time) or birth_time.tzinfo is not None:
        raise TypeError("Birth time must be a local time without a timezone.")
    if fold is not None and (
        isinstance(fold, bool) or fold not in (0, 1)
    ):
        raise ValueError("DST occurrence must be first (0), second (1), or unset.")
    if not isinstance(timezone_name, str) or not timezone_name.strip():
        raise BirthDetailsError("A birthplace timezone is required.")

    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise BirthDetailsError(
            f"Unknown IANA timezone: {timezone_name}"
        ) from exc

    local_naive = datetime.combine(birth_date, birth_time)
    valid_instants: Dict[datetime, int] = {}
    for candidate_fold in (0, 1):
        local_aware = local_naive.replace(tzinfo=zone, fold=candidate_fold)
        utc_instant = local_aware.astimezone(timezone.utc)
        round_trip = utc_instant.astimezone(zone).replace(tzinfo=None)
        if round_trip == local_naive:
            valid_instants[utc_instant] = candidate_fold

    if not valid_instants:
        raise BirthDetailsError(
            "That local birth time did not exist because the clock changed "
            "for daylight saving time."
        )
    if len(valid_instants) > 1:
        if fold is None:
            raise BirthDetailsError(
                "That local birth time occurred twice when daylight saving "
                "time ended. Choose the first or second occurrence."
            )
        selected = local_naive.replace(tzinfo=zone, fold=fold)
        return selected.astimezone(timezone.utc)

    return next(iter(valid_instants))


def _utc_datetime_at_local_boundary(
    local_naive: datetime,
    zone: ZoneInfo,
) -> datetime:
    """Resolve a local midnight, choosing the first instant within the date."""
    valid_instants = []
    after_gap_instants = []
    for candidate_fold in (0, 1):
        local_aware = local_naive.replace(tzinfo=zone, fold=candidate_fold)
        utc_instant = local_aware.astimezone(timezone.utc)
        round_trip = utc_instant.astimezone(zone)
        round_trip_naive = round_trip.replace(tzinfo=None)
        if round_trip_naive == local_naive:
            valid_instants.append(utc_instant)
        elif round_trip_naive > local_naive:
            after_gap_instants.append(utc_instant)
    if valid_instants:
        return min(valid_instants)
    if after_gap_instants:
        return min(after_gap_instants)
    raise BirthDetailsError(
        "The local calendar date could not be resolved in this timezone."
    )


def calculate_rasis_for_local_date(
    birth_date: date,
    timezone_name: str,
) -> Tuple[str, ...]:
    """Return all Rasis occupied during a complete local calendar date."""
    validated_date = validate_birth_date(birth_date)
    if not isinstance(timezone_name, str) or not timezone_name.strip():
        raise BirthDetailsError("A birthplace timezone is required.")
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise BirthDetailsError(
            f"Unknown IANA timezone: {timezone_name}"
        ) from exc

    start = _utc_datetime_at_local_boundary(
        datetime.combine(validated_date, time.min),
        zone,
    )
    end = _utc_datetime_at_local_boundary(
        datetime.combine(validated_date + timedelta(days=1), time.min),
        zone,
    )
    if end <= start:
        raise BirthDetailsError(
            "The local calendar date has an invalid timezone interval."
        )

    positions = []
    instant = start
    interval = timedelta(minutes=30)
    while instant < end:
        positions.append(calculate_moon_position(instant).janma_rasi)
        instant += interval
    positions.append(
        calculate_moon_position(end - timedelta(microseconds=1)).janma_rasi
    )
    return tuple(dict.fromkeys(positions))


def rasi_from_sidereal_longitude(longitude: float) -> str:
    """Return a Vedic Rasi for a sidereal longitude in degrees."""
    if isinstance(longitude, bool) or not isinstance(longitude, (int, float)):
        raise TypeError("Sidereal longitude must be a number.")
    if not math.isfinite(longitude):
        raise ValueError("Sidereal longitude must be finite.")
    normalized = float(longitude) % 360.0
    return RASI_NAMES[int(normalized // 30.0)]


def calculate_moon_position(utc_datetime: datetime) -> MoonPosition:
    """Calculate geocentric Moon longitude with Lahiri ayanamsa."""
    if (
        not isinstance(utc_datetime, datetime)
        or utc_datetime.tzinfo is None
        or utc_datetime.utcoffset() is None
    ):
        raise TypeError("Birth instant must be a timezone-aware datetime.")
    utc_instant = utc_datetime.astimezone(timezone.utc)
    hour = (
        utc_instant.hour
        + utc_instant.minute / 60.0
        + utc_instant.second / 3600.0
        + utc_instant.microsecond / 3_600_000_000.0
    )
    julian_day = swe.julday(
        utc_instant.year,
        utc_instant.month,
        utc_instant.day,
        hour,
        swe.GREG_CAL,
    )

    try:
        with _EPHEMERIS_LOCK:
            swe.set_sid_mode(swe.SIDM_LAHIRI, 0, 0)
            tropical_position, _ = swe.calc_ut(
                julian_day,
                swe.MOON,
                swe.FLG_SWIEPH,
            )
            ayanamsa = swe.get_ayanamsa_ut(julian_day)
    except swe.Error as exc:
        raise BirthDetailsError(
            "Swiss Ephemeris could not calculate the Moon position."
        ) from exc

    sidereal_longitude = (tropical_position[0] - ayanamsa) % 360.0
    return MoonPosition(
        utc_datetime=utc_instant,
        sidereal_longitude=sidereal_longitude,
        ayanamsa_degrees=ayanamsa,
        janma_rasi=rasi_from_sidereal_longitude(sidereal_longitude),
    )


def calculate_janma_rasi(
    birth_date: date,
    birth_time: time,
    timezone_name: str,
    *,
    fold: Optional[int] = None,
) -> MoonPosition:
    """Convert exact local birth details to UTC and calculate the Moon Rasi."""
    validated_date = validate_birth_date(birth_date)
    utc_instant = _utc_datetime_for_birth(
        validated_date,
        birth_time,
        timezone_name,
        fold,
    )
    return calculate_moon_position(utc_instant)


def calculate_birth_chart(
    birth_date: date,
    birth_time: Optional[time],
    city: str,
    country: Optional[str] = None,
    *,
    fold: Optional[int] = None,
    known_rasi: Optional[str] = None,
    selected_birthplace: Optional[Birthplace] = None,
) -> BirthChart:
    """Resolve a birthplace and calculate or confirm its Lahiri Moon Rasi."""
    validated_date = validate_birth_date(birth_date)
    if not isinstance(city, str) or not city.strip():
        raise BirthDetailsError("Enter a birth city.")

    birthplace = resolve_birthplace(
        city,
        country,
        selected=selected_birthplace,
    )
    if known_rasi is not None:
        if not isinstance(known_rasi, str) or known_rasi not in RASI_NAMES:
            raise BirthDetailsError("Select a valid Janma Rasi.")
        if birth_time is not None and (
            not isinstance(birth_time, time) or birth_time.tzinfo is not None
        ):
            raise TypeError("Birth time must be a local time without a timezone.")
        return BirthChart(
            validated_date,
            birth_time,
            birthplace,
            None,
            known_rasi,
            (known_rasi,),
            "manual",
        )

    if birth_time is None:
        if fold is not None:
            raise ValueError("A DST occurrence can only be used with a birth time.")
        possible_rasis = calculate_rasis_for_local_date(
            validated_date,
            birthplace.timezone_name,
        )
        confirmed_rasi = (
            possible_rasis[0] if len(possible_rasis) == 1 else None
        )
        return BirthChart(
            validated_date,
            None,
            birthplace,
            None,
            confirmed_rasi,
            possible_rasis,
            "date_based" if confirmed_rasi is not None else "uncertain",
        )

    moon_position = calculate_janma_rasi(
        validated_date,
        birth_time,
        birthplace.timezone_name,
        fold=fold,
    )
    return BirthChart(
        birth_date=validated_date,
        birth_time=birth_time,
        birthplace=birthplace,
        moon_position=moon_position,
        janma_rasi=moon_position.janma_rasi,
        possible_rasis=(moon_position.janma_rasi,),
        source="exact",
    )
