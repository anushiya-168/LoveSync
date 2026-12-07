"""Deterministic zodiac compatibility analysis for entertainment."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, Mapping, Optional, Tuple, Union


DateInput = Union[str, date, datetime]


@dataclass(frozen=True)
class ZodiacSign:
    """A zodiac sign and its astrological attributes."""

    name: str
    element: str
    modality: str
    start_month: int
    start_day: int
    end_month: int
    end_day: int

    def to_dict(self) -> Dict[str, object]:
        """Return a display-friendly dictionary."""
        return {
            "name": self.name,
            "element": self.element,
            "modality": self.modality,
        }


@dataclass(frozen=True)
class ZodiacCompatibilityResult:
    """The complete result of comparing two birth dates."""

    sign1: str
    sign2: str
    element1: str
    element2: str
    modality1: str
    modality2: str
    score: int
    explanation: str
    elemental_similarity: str
    strengths: Tuple[str, ...]
    challenges: Tuple[str, ...]

    def to_dict(self) -> Dict[str, object]:
        """Return a dictionary representation for application consumers."""
        return {
            "sign1": self.sign1,
            "sign2": self.sign2,
            "element1": self.element1,
            "element2": self.element2,
            "modality1": self.modality1,
            "modality2": self.modality2,
            "score": self.score,
            "explanation": self.explanation,
            "elemental_similarity": self.elemental_similarity,
            "strengths": list(self.strengths),
            "challenges": list(self.challenges),
        }

    def __getitem__(self, key: str) -> object:
        """Provide dictionary-style read access."""
        result = self.to_dict()
        if key not in result:
            raise KeyError(key)
        return result[key]


class ZodiacMatcher:
    """Match zodiac signs from birth dates.

    Zodiac descriptions are entertainment features and are not scientific
    relationship advice.
    """

    SIGNS: Tuple[ZodiacSign, ...] = (
        ZodiacSign("Aries", "Fire", "Cardinal", 3, 21, 4, 19),
        ZodiacSign("Taurus", "Earth", "Fixed", 4, 20, 5, 20),
        ZodiacSign("Gemini", "Air", "Mutable", 5, 21, 6, 20),
        ZodiacSign("Cancer", "Water", "Cardinal", 6, 21, 7, 22),
        ZodiacSign("Leo", "Fire", "Fixed", 7, 23, 8, 22),
        ZodiacSign("Virgo", "Earth", "Mutable", 8, 23, 9, 22),
        ZodiacSign("Libra", "Air", "Cardinal", 9, 23, 10, 22),
        ZodiacSign("Scorpio", "Water", "Fixed", 10, 23, 11, 21),
        ZodiacSign("Sagittarius", "Fire", "Mutable", 11, 22, 12, 21),
        ZodiacSign("Capricorn", "Earth", "Cardinal", 12, 22, 1, 19),
        ZodiacSign("Aquarius", "Air", "Fixed", 1, 20, 2, 18),
        ZodiacSign("Pisces", "Water", "Mutable", 2, 19, 3, 20),
    )

    ELEMENTS = ("Fire", "Earth", "Air", "Water")
    MODALITIES = ("Cardinal", "Fixed", "Mutable")

    def __init__(self) -> None:
        """Initialize sign indexes for maintainable lookups."""
        self._signs_by_name = {
            sign.name.casefold(): sign for sign in self.SIGNS
        }

    @classmethod
    def parse_birth_date(cls, birth_date: DateInput) -> date:
        """Parse and validate a birth date.

        ISO 8601 strings (``YYYY-MM-DD``) are accepted, as are ``date`` and
        ``datetime`` values.
        """
        if isinstance(birth_date, datetime):
            parsed = birth_date.date()
        elif isinstance(birth_date, date):
            parsed = birth_date
        elif isinstance(birth_date, str):
            try:
                parsed = datetime.strptime(
                    birth_date.strip(), "%Y-%m-%d"
                ).date()
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    "Birth date must use ISO format YYYY-MM-DD."
                ) from exc
        else:
            raise TypeError(
                "Birth date must be a YYYY-MM-DD string or date."
            )

        if parsed > date.today():
            raise ValueError("Birth date cannot be in the future.")
        return parsed

    @classmethod
    def get_sign(cls, birth_date: DateInput) -> ZodiacSign:
        """Identify the zodiac sign for a birth date."""
        parsed = cls.parse_birth_date(birth_date)
        month_day = (parsed.month, parsed.day)

        for sign in cls.SIGNS:
            if sign.name == "Capricorn":
                if month_day >= (12, 22) or month_day <= (1, 19):
                    return sign
                continue
            start = (sign.start_month, sign.start_day)
            end = (sign.end_month, sign.end_day)
            if start <= month_day <= end:
                return sign

        raise ValueError("Unable to identify zodiac sign for birth date.")

    @classmethod
    def get_zodiac_sign(cls, birth_date: DateInput) -> ZodiacSign:
        """Alias for :meth:`get_sign`."""
        return cls.get_sign(birth_date)

    def get_sign_by_name(self, name: str) -> ZodiacSign:
        """Return zodiac metadata for a name."""
        if not isinstance(name, str) or not name.strip():
            raise TypeError("Zodiac sign name must be a non-empty string.")
        try:
            return self._signs_by_name[name.strip().casefold()]
        except KeyError as exc:
            raise ValueError(f"Unknown zodiac sign: {name}") from exc

    @staticmethod
    def _element_score(element1: str, element2: str) -> int:
        """Score a pair of elements on a fixed 0--100 scale."""
        if element1 == element2:
            return 100

        harmonious = {
            frozenset(("Fire", "Air")),
            frozenset(("Earth", "Water")),
        }
        if frozenset((element1, element2)) in harmonious:
            return 85
        if frozenset((element1, element2)) in {
            frozenset(("Fire", "Water")),
            frozenset(("Earth", "Air")),
        }:
            return 45
        return 60

    @staticmethod
    def _modality_score(modality1: str, modality2: str) -> int:
        """Score modality agreement."""
        if modality1 == modality2:
            return 90
        return 70

    @classmethod
    def calculate_score(
        cls,
        birth_date1: DateInput,
        birth_date2: DateInput,
    ) -> int:
        """Calculate a deterministic 0--100 zodiac compatibility score."""
        sign1 = cls.get_sign(birth_date1)
        sign2 = cls.get_sign(birth_date2)

        element_score = cls._element_score(
            sign1.element, sign2.element
        )
        modality_score = cls._modality_score(
            sign1.modality, sign2.modality
        )

        sign_pair = tuple(sorted((sign1.name, sign2.name)))
        pair_bonus = 0
        if sign_pair[0] == sign_pair[1]:
            pair_bonus = 10
        elif abs(cls.SIGNS.index(sign1) - cls.SIGNS.index(sign2)) in (5, 7):
            pair_bonus = 8

        score = round(
            (element_score * 0.60)
            + (modality_score * 0.35)
            + (pair_bonus * 0.05)
        )
        return max(0, min(100, score))

    @classmethod
    def calculate_compatibility(
        cls,
        birth_date1: DateInput,
        birth_date2: DateInput,
    ) -> ZodiacCompatibilityResult:
        """Calculate a complete zodiac compatibility result."""
        sign1 = cls.get_sign(birth_date1)
        sign2 = cls.get_sign(birth_date2)
        score = cls.calculate_score(birth_date1, birth_date2)

        if sign1.element == sign2.element:
            elemental_similarity = (
                f"Shared {sign1.element} energy creates natural "
                "understanding and familiar relationship rhythms."
            )
        elif frozenset((sign1.element, sign2.element)) in {
            frozenset(("Fire", "Air")),
            frozenset(("Earth", "Water")),
        }:
            elemental_similarity = (
                f"{sign1.element} and {sign2.element} are naturally "
                "supportive elements that tend to complement each other."
            )
        else:
            elemental_similarity = (
                f"{sign1.element} and {sign2.element} bring contrasting "
                "perspectives that may require extra awareness."
            )

        if score >= 85:
            tone = (
                "This pair has strong entertainment-style zodiac synergy."
            )
        elif score >= 65:
            tone = (
                "This pair has a promising mix of common ground "
                "and curiosity."
            )
        else:
            tone = (
                "This pair may need patience and clear communication "
                "to bridge their differences."
            )

        explanation = (
            f"{sign1.name} and {sign2.name}: {tone} "
            "The result is playful entertainment, not scientific advice."
        )

        strengths = cls._get_strengths(sign1, sign2)
        challenges = cls._get_challenges(sign1, sign2)
        return ZodiacCompatibilityResult(
            sign1=sign1.name,
            sign2=sign2.name,
            element1=sign1.element,
            element2=sign2.element,
            modality1=sign1.modality,
            modality2=sign2.modality,
            score=score,
            explanation=explanation,
            elemental_similarity=elemental_similarity,
            strengths=strengths,
            challenges=challenges,
        )

    @classmethod
    def _get_strengths(
        cls,
        sign1: ZodiacSign,
        sign2: ZodiacSign,
    ) -> Tuple[str, ...]:
        """Generate strengths for the pair."""
        strengths = []
        if sign1.element == sign2.element:
            strengths.append(
                f"Shared {sign1.element} values can create intuitive trust."
            )
        else:
            strengths.append(
                "Complementary perspectives can broaden each person's "
                "viewpoint."
            )
        if sign1.modality == sign2.modality:
            strengths.append(
                f"Similar {sign1.modality} rhythms support shared planning."
            )
        else:
            strengths.append(
                "Different modalities can balance initiative with flexibility."
            )
        return tuple(strengths)

    @classmethod
    def _get_challenges(
        cls,
        sign1: ZodiacSign,
        sign2: ZodiacSign,
    ) -> Tuple[str, ...]:
        """Generate potential challenges for the pair."""
        challenges = []
        if frozenset((sign1.element, sign2.element)) in {
            frozenset(("Fire", "Water")),
            frozenset(("Earth", "Air")),
        }:
            challenges.append(
                "Elemental differences may require patience around "
                "emotional and practical needs."
            )
        else:
            challenges.append(
                "Assuming shared preferences could create avoidable "
                "misunderstandings."
            )
        if sign1.modality != sign2.modality:
            challenges.append(
                "Approach differences may affect pace and decision-making."
            )
        else:
            challenges.append(
                f"Two {sign1.modality} approaches may benefit from flexibility."
            )
        return tuple(challenges)