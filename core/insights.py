"""Combine LoveSync compatibility engines into relationship insights."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, Optional, Sequence, Tuple, Union

from core.personality import PersonalityCompatibilityResult
from core.zodiac import ZodiacCompatibilityResult


EngineResult = Union[
    Mapping[str, object],
    PersonalityCompatibilityResult,
    ZodiacCompatibilityResult,
]
OptionalEngineResult = Optional[EngineResult]


@dataclass(frozen=True)
class RelationshipInsightsResult:
    """Dashboard-ready relationship summary from available engines."""

    overall_score: Optional[int]
    summary: str
    strongest_areas: Tuple[str, ...]
    preference_differences: Tuple[str, ...]
    suggestions: Tuple[str, ...]
    positive_insights: Tuple[str, ...]
    neutral_insights: Tuple[str, ...]
    improvement_insights: Tuple[str, ...]
    engine_scores: Mapping[str, int]
    missing_engines: Tuple[str, ...]
    disclaimer: str

    def to_dict(self) -> Dict[str, object]:
        """Return a JSON-friendly representation for dashboard rendering."""
        return {
            "overall_score": self.overall_score,
            "summary": self.summary,
            "strongest_areas": list(self.strongest_areas),
            "preference_differences": list(self.preference_differences),
            "suggestions": list(self.suggestions),
            "positive_insights": list(self.positive_insights),
            "neutral_insights": list(self.neutral_insights),
            "improvement_insights": list(self.improvement_insights),
            "engine_scores": dict(self.engine_scores),
            "missing_engines": list(self.missing_engines),
            "disclaimer": self.disclaimer,
        }


class RelationshipInsights:
    """Generate deterministic, non-scientific insights from three engines.

    Inputs may be the engines' result dataclasses or their ``to_dict()``
    representations. A missing engine is reported and excluded from the
    overall average; malformed or out-of-range results raise clear errors.
    """

    ENGINE_NAMES = ("love", "personality", "zodiac")
    DISCLAIMER = (
        "Compatibility scores and zodiac interpretations are for "
        "entertainment and reflection only; they do not scientifically "
        "predict relationship success."
    )

    def analyze(
        self,
        love_result: OptionalEngineResult,
        personality_result: OptionalEngineResult,
        zodiac_result: OptionalEngineResult,
        names: Optional[Sequence[str]] = None,
    ) -> RelationshipInsightsResult:
        """Combine available engine results into a complete insight report.

        Args:
            love_result: Result from ``LoveCalculator.calculate`` or mapping.
            personality_result: Personality result dataclass or mapping.
            zodiac_result: Zodiac result dataclass or mapping.
            names: Optional pair of display names for personalized wording.

        Returns:
            A dashboard-ready result. Missing engines are excluded from the
            average and clearly listed.

        Raises:
            TypeError: If a result, score, or names argument has an invalid type.
            ValueError: If a result is malformed or has an invalid score.
        """
        normalized = {
            "love": self._read_result(love_result, "love"),
            "personality": self._read_result(
                personality_result, "personality"
            ),
            "zodiac": self._read_result(zodiac_result, "zodiac"),
        }
        display_names = self._validate_names(names)
        love_data = normalized["love"]
        if names is None and love_data is not None and "names" in love_data:
            display_names = self._validate_names(love_data["names"])
        missing = tuple(
            name for name, result in normalized.items() if result is None
        )
        available = {
            name: result for name, result in normalized.items()
            if result is not None
        }
        engine_scores = {
            name: result["score"] for name, result in available.items()
        }
        overall_score = (
            round(sum(engine_scores.values()) / len(engine_scores))
            if engine_scores
            else None
        )

        strongest_areas = self._strongest_areas(available)
        preference_differences = self._preference_differences(available)
        suggestions = self._suggestions(
            available, preference_differences, display_names
        )
        positive, neutral, improvement = self._insight_groups(
            available,
            overall_score,
            strongest_areas,
            preference_differences,
            missing,
            display_names,
        )
        summary = self._summary(
            overall_score, missing, display_names
        )

        return RelationshipInsightsResult(
            overall_score=overall_score,
            summary=summary,
            strongest_areas=strongest_areas,
            preference_differences=preference_differences,
            suggestions=suggestions,
            positive_insights=positive,
            neutral_insights=neutral,
            improvement_insights=improvement,
            engine_scores=engine_scores,
            missing_engines=missing,
            disclaimer=self.DISCLAIMER,
        )

    @classmethod
    def _validate_names(
        cls,
        names: Optional[Sequence[str]],
    ) -> Tuple[str, str]:
        """Validate optional display names and provide safe defaults."""
        if names is None:
            return ("you", "your partner")
        if isinstance(names, (str, bytes)) or not isinstance(names, Sequence):
            raise TypeError("Names must be a sequence containing two names.")
        if len(names) != 2:
            raise ValueError("Exactly two names must be provided.")
        if any(not isinstance(name, str) or not name.strip() for name in names):
            raise ValueError("Both names must be non-empty strings.")
        return names[0].strip(), names[1].strip()

    @classmethod
    def _read_result(
        cls,
        result: OptionalEngineResult,
        engine_name: str,
    ) -> Optional[Dict[str, object]]:
        """Convert and validate one engine result."""
        if result is None:
            return None

        if isinstance(result, Mapping):
            data = dict(result)
        else:
            to_dict = getattr(result, "to_dict", None)
            if callable(to_dict):
                data = to_dict()
            elif engine_name == "love" and hasattr(result, "__dict__"):
                data = vars(result)
            else:
                raise TypeError(
                    f"{engine_name.title()} result must be a mapping or "
                    "a supported engine result."
                )

        if not isinstance(data, Mapping):
            raise TypeError(
                f"{engine_name.title()} result must convert to a mapping."
            )
        result_data = dict(data)
        if "score" not in result_data:
            raise ValueError(
                f"{engine_name.title()} result is missing its score."
            )

        score = result_data["score"]
        if isinstance(score, bool) or not isinstance(score, int):
            raise TypeError(
                f"{engine_name.title()} score must be an integer."
            )
        if not 0 <= score <= 100:
            raise ValueError(
                f"{engine_name.title()} score must be between 0 and 100."
            )
        result_data["score"] = score

        if engine_name == "personality":
            cls._validate_string_collection(
                result_data, "matching_traits", engine_name
            )
            cls._validate_string_collection(
                result_data, "differing_traits", engine_name
            )
            cls._validate_string_collection(
                result_data, "insights", engine_name
            )
            trait_scores = result_data.get("trait_scores", {})
            if not isinstance(trait_scores, Mapping):
                raise TypeError("Personality trait_scores must be a mapping.")
            for trait, trait_score in trait_scores.items():
                if not isinstance(trait, str):
                    raise TypeError("Personality trait names must be strings.")
                cls._validate_score(trait_score, f"trait {trait}")
            result_data["trait_scores"] = dict(trait_scores)
        elif engine_name == "zodiac":
            for field in ("strengths", "challenges"):
                cls._validate_string_collection(
                    result_data, field, engine_name
                )
            for field in ("explanation", "elemental_similarity"):
                value = result_data.get(field)
                if value is not None and not isinstance(value, str):
                    raise TypeError(
                        f"Zodiac {field} must be a string when provided."
                    )

        return result_data

    @staticmethod
    def _validate_score(value: object, label: str) -> None:
        """Validate a score value."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{label} score must be an integer.")
        if not 0 <= value <= 100:
            raise ValueError(f"{label} score must be between 0 and 100.")

    @staticmethod
    def _validate_string_collection(
        data: Mapping[str, object],
        field: str,
        engine_name: str,
    ) -> None:
        """Validate an optional sequence of strings in a result."""
        value = data.get(field, ())
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            raise TypeError(
                f"{engine_name.title()} {field} must be a sequence of strings."
            )
        if any(not isinstance(item, str) for item in value):
            raise TypeError(
                f"{engine_name.title()} {field} must contain only strings."
            )

    @classmethod
    def _strongest_areas(
        cls,
        results: Mapping[str, Dict[str, object]],
    ) -> Tuple[str, ...]:
        """Rank the strongest detailed compatibility areas."""
        candidates = []
        personality = results.get("personality")
        if personality is not None:
            scores = personality.get("trait_scores", {})
            for trait, score in scores.items():
                candidates.append((score, trait))

            for trait in personality.get("matching_traits", ()):
                if not any(label == trait for _, label in candidates):
                    candidates.append((100, trait))

        zodiac = results.get("zodiac")
        if zodiac is not None:
            for strength in zodiac.get("strengths", ()):
                candidates.append((zodiac["score"], strength))
            similarity = zodiac.get("elemental_similarity")
            if similarity:
                candidates.append((zodiac["score"], similarity))

        love = results.get("love")
        if love is not None:
            candidates.append((love["score"], "Name-based connection"))

        candidates.sort(key=lambda item: (-item[0], item[1].casefold()))
        return cls._unique(item[1] for item in candidates[:4])

    @classmethod
    def _preference_differences(
        cls,
        results: Mapping[str, Dict[str, object]],
    ) -> Tuple[str, ...]:
        """Collect distinct preference differences from available engines."""
        differences = []
        personality = results.get("personality")
        if personality is not None:
            differences.extend(personality.get("differing_traits", ()))

        zodiac = results.get("zodiac")
        if zodiac is not None:
            element1 = zodiac.get("element1")
            element2 = zodiac.get("element2")
            if element1 and element2 and element1 != element2:
                differences.append(
                    f"Different elemental styles ({element1} and {element2})"
                )
            if zodiac.get("modality1") and zodiac.get("modality2"):
                if zodiac["modality1"] != zodiac["modality2"]:
                    differences.append(
                        "Different approaches to pace and decision-making"
                    )
            differences.extend(zodiac.get("challenges", ()))

        return cls._unique(differences)

    @staticmethod
    def _unique(values: Sequence[str]) -> Tuple[str, ...]:
        """Preserve order while removing duplicate strings."""
        return tuple(dict.fromkeys(value for value in values if value))

    @classmethod
    def _suggestions(
        cls,
        results: Mapping[str, Dict[str, object]],
        differences: Sequence[str],
        names: Tuple[str, str],
    ) -> Tuple[str, ...]:
        """Produce practical suggestions tied to reported differences."""
        first, second = names
        suggestions = []
        personality = results.get("personality")
        if personality is not None:
            differing = personality.get("differing_traits", ())
            for trait in differing[:3]:
                suggestions.append(
                    f"{first} and {second}: set aside time to discuss "
                    f"what each of you needs around {trait.lower()}."
                )

        zodiac = results.get("zodiac")
        if zodiac is not None and zodiac.get("challenges"):
            suggestions.append(
                f"{first} and {second}: use the zodiac contrast as a "
                "conversation prompt, and ask before assuming preferences."
            )

        if not suggestions and differences:
            suggestions.append(
                f"{first} and {second}: choose one difference to discuss "
                "curiously, then agree on a small experiment together."
            )
        if not suggestions:
            suggestions.append(
                f"{first} and {second}: keep checking in about what feels "
                "supportive as your needs change."
            )
        return cls._unique(suggestions)

    @classmethod
    def _insight_groups(
        cls,
        results: Mapping[str, Dict[str, object]],
        overall_score: Optional[int],
        strongest: Sequence[str],
        differences: Sequence[str],
        missing: Sequence[str],
        names: Tuple[str, str],
    ) -> Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...]]:
        """Generate positive, neutral, and improvement-focused statements."""
        first, second = names
        positive = []
        neutral = []
        improvement = []

        if strongest:
            positive.append(
                f"{first} and {second} can build on shared strengths in "
                f"{', '.join(strongest[:2])}."
            )
        love = results.get("love")
        if love is not None and love["score"] >= 75:
            positive.append(
                "The name-based compatibility score is high; enjoy it as a "
                "lighthearted conversation starter."
            )

        personality = results.get("personality")
        if personality is not None:
            for insight in personality.get("insights", ()):
                if insight not in positive:
                    neutral.append(insight)

        zodiac = results.get("zodiac")
        if zodiac is not None:
            for text in (
                zodiac.get("explanation"),
                zodiac.get("elemental_similarity"),
            ):
                if text and text not in neutral:
                    neutral.append(text)

        if overall_score is not None:
            neutral.append(
                f"The available engine scores average {overall_score}/100; "
                "use the component details for context rather than treating "
                "the number as a prediction."
            )
        else:
            neutral.append(
                "No engine results are available yet, so an overall "
                "compatibility summary cannot be calculated."
            )

        if differences:
            improvement.append(
                "Different preferences are conversation prompts, not "
                "incompatibilities. Discuss expectations without judgment."
            )
        if missing:
            improvement.append(
                "Complete the missing " + ", ".join(missing)
                + " assessment(s) for a fuller, more balanced overview."
            )
        if not improvement:
            improvement.append(
                "Keep communicating openly and revisit shared expectations "
                "as circumstances change."
            )

        return (
            cls._unique(positive),
            cls._unique(neutral),
            cls._unique(improvement),
        )

    @staticmethod
    def _summary(
        overall_score: Optional[int],
        missing: Sequence[str],
        names: Tuple[str, str],
    ) -> str:
        """Create a concise, non-predictive overall summary."""
        first, second = names
        if overall_score is None:
            return (
                f"No compatibility results are available for {first} and "
                f"{second} yet. Add engine results to create a summary."
            )
        if overall_score >= 80:
            outlook = "The available results highlight several promising areas."
        elif overall_score >= 60:
            outlook = (
                "The available results suggest a blend of shared ground "
                "and areas to explore."
            )
        else:
            outlook = (
                "The available results point to topics worth discussing "
                "with curiosity and care."
            )
        if missing:
            outlook += " This overview is partial."
        return (
            f"{first} and {second}: {outlook} The score is a descriptive "
            "summary of these tools, not a prediction of relationship success."
        )