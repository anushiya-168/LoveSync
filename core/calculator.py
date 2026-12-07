"""Name-based love compatibility calculations."""

from __future__ import annotations

import hashlib
import unicodedata
from typing import Dict


class LoveCalculator:
    """Calculate a deterministic compatibility score for two names.

    Names are Unicode-normalized, case-folded, trimmed, and have repeated
    whitespace collapsed before hashing.  The names are sorted before hashing
    so swapping the arguments does not change the result.
    """

    MIN_NAME_LENGTH = 1
    MAX_NAME_LENGTH = 100

    @classmethod
    def normalize_name(cls, name: str) -> str:
        """Return the canonical form of a name.

        Args:
            name: Name to normalize.

        Returns:
            A Unicode NFKC, case-folded, whitespace-collapsed name.

        Raises:
            TypeError: If ``name`` is not a string.
            ValueError: If ``name`` is empty or exceeds 100 characters.
        """
        if not isinstance(name, str):
            raise TypeError("Name must be a string.")

        normalized = unicodedata.normalize("NFKC", name)
        normalized = " ".join(normalized.strip().casefold().split())

        if len(normalized) < cls.MIN_NAME_LENGTH:
            raise ValueError("Name cannot be empty or contain only whitespace.")
        if len(normalized) > cls.MAX_NAME_LENGTH:
            raise ValueError("Name cannot contain more than 100 characters.")

        return normalized

    @classmethod
    def calculate_score(cls, name1: str, name2: str) -> int:
        """Calculate a compatibility score from 0 through 100.

        The first eight hexadecimal characters of the SHA-256 pair digest
        provide a stable, evenly distributed integer that is mapped into the
        inclusive score range.
        """
        normalized_names = sorted(
            (cls.normalize_name(name1), cls.normalize_name(name2))
        )
        pair = "\0".join(normalized_names)

        try:
            digest = hashlib.sha256(pair.encode("utf-8")).digest()
        except UnicodeEncodeError as exc:
            raise ValueError("Names must contain valid Unicode text.") from exc

        score = int.from_bytes(digest[:4], byteorder="big") % 101
        return score

    @classmethod
    def get_category(cls, score: int) -> str:
        """Convert a score to a compatibility category.

        Raises:
            TypeError: If ``score`` is not an integer.
            ValueError: If ``score`` is outside 0 through 100.
        """
        if isinstance(score, bool) or not isinstance(score, int):
            raise TypeError("Compatibility score must be an integer.")
        if not 0 <= score <= 100:
            raise ValueError("Compatibility score must be between 0 and 100.")

        if score >= 90:
            return "Soulmate Match"
        if score >= 75:
            return "Excellent Match"
        if score >= 60:
            return "Good Match"
        if score >= 40:
            return "Fair Match"
        return "Low Compatibility"

    @classmethod
    def get_message(cls, name1: str, name2: str, score: int) -> str:
        """Generate a meaningful result message for a calculated pair."""
        first = cls.normalize_name(name1).title()
        second = cls.normalize_name(name2).title()
        category = cls.get_category(score)

        messages = {
            "Soulmate Match": (
                f"{first} and {second} have an extraordinary connection "
                "built for lasting love."
            ),
            "Excellent Match": (
                f"{first} and {second} share strong chemistry and "
                "excellent relationship potential."
            ),
            "Good Match": (
                f"{first} and {second} are naturally compatible, with "
                "plenty of room to grow together."
            ),
            "Fair Match": (
                f"{first} and {second} have meaningful potential if both "
                "partners communicate with care."
            ),
            "Low Compatibility": (
                f"{first} and {second} may need patience, understanding, "
                "and extra effort to thrive together."
            ),
        }
        return messages[category]

    @classmethod
    def calculate(cls, name1: str, name2: str) -> Dict[str, object]:
        """Calculate and describe compatibility for two names."""
        score = cls.calculate_score(name1, name2)
        normalized_name1 = cls.normalize_name(name1)
        normalized_name2 = cls.normalize_name(name2)
        category = cls.get_category(score)
        message = cls.get_message(
            normalized_name1, normalized_name2, score
        )

        return {
            "names": [normalized_name1, normalized_name2],
            "score": score,
            "category": category,
            "message": message,
        }

    @classmethod
    def calculate_compatibility(cls, name1: str, name2: str) -> Dict[str, object]:
        """Alias for :meth:`calculate` for an explicit compatibility API."""
        return cls.calculate(name1, name2)