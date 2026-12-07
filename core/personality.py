"""Deterministic personality compatibility analysis."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, Optional, Sequence, Tuple


@dataclass(frozen=True)
class AnswerOption:
    """A structured answer with its weights for relevant traits."""

    value: str
    label: str
    weights: Mapping[str, float]

    def to_dict(self) -> Dict[str, object]:
        """Convert the option to a display-friendly dictionary."""
        return {
            "value": self.value,
            "label": self.label,
            "weights": dict(self.weights),
        }


@dataclass(frozen=True)
class PersonalityQuestion:
    """A personality question and its weighted answer choices."""

    question_id: str
    trait: str
    prompt: str
    options: Tuple[AnswerOption, ...]

    def to_dict(self) -> Dict[str, object]:
        """Convert the question to a display-friendly dictionary."""
        return {
            "question_id": self.question_id,
            "trait": self.trait,
            "prompt": self.prompt,
            "options": [option.to_dict() for option in self.options],
        }


@dataclass(frozen=True)
class PersonalityCompatibilityResult:
    """The complete result of a two-personality comparison."""

    score: int
    trait_scores: Mapping[str, int]
    matching_traits: Tuple[str, ...]
    differing_traits: Tuple[str, ...]
    insights: Tuple[str, ...]
    missing_answers: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, object]:
        """Return a dictionary representation for application consumers."""
        return {
            "score": self.score,
            "trait_scores": dict(self.trait_scores),
            "matching_traits": list(self.matching_traits),
            "differing_traits": list(self.differing_traits),
            "insights": list(self.insights),
            "missing_answers": list(self.missing_answers),
        }

    def __getitem__(self, key: str) -> object:
        """Provide read-only dictionary-style access for compatibility."""
        if key not in self.to_dict():
            raise KeyError(key)
        return self.to_dict()[key]


class PersonalityMatcher:
    """Match two people using deterministic personality trait scoring."""

    TRAITS = (
        "Communication",
        "Emotional Intelligence",
        "Trust",
        "Romantic Expression",
        "Conflict Resolution",
        "Social Preferences",
        "Lifestyle",
        "Future Goals",
    )
    MATCH_THRESHOLD = 0.75
    DIFFERENCE_THRESHOLD = 2.0

    def __init__(
        self,
        questions: Optional[Sequence[PersonalityQuestion]] = None,
    ) -> None:
        """Initialize a matcher with the default catalog or supplied questions."""
        if questions is None:
            questions = self._build_default_questions()
        if not isinstance(questions, Sequence):
            raise TypeError("Questions must be a sequence.")
        if not questions:
            raise ValueError("At least one personality question is required.")
        if any(not isinstance(question, PersonalityQuestion) for question in questions):
            raise TypeError("Every question must be a PersonalityQuestion.")

        self.questions: Tuple[PersonalityQuestion, ...] = tuple(questions)
        self._questions_by_id = {
            question.question_id: question for question in self.questions
        }
        if len(self._questions_by_id) != len(self.questions):
            raise ValueError("Question IDs must be unique.")

    @classmethod
    def _scale_options(
        cls,
        trait: str,
        low_label: str,
        medium_label: str,
        high_label: str,
    ) -> Tuple[AnswerOption, ...]:
        """Build three common 1--5 weighted options for a trait."""
        return (
            AnswerOption(
                value="low",
                label=low_label,
                weights={trait: 1.0},
            ),
            AnswerOption(
                value="medium",
                label=medium_label,
                weights={trait: 3.0},
            ),
            AnswerOption(
                value="high",
                label=high_label,
                weights={trait: 5.0},
            ),
        )

    @classmethod
    def _build_default_questions(cls) -> Tuple[PersonalityQuestion, ...]:
        """Build the maintainable default question catalog."""
        return (
            PersonalityQuestion(
                "q1",
                "Communication",
                "How openly do you share thoughts and feelings?",
                cls._scale_options(
                    "Communication",
                    "I keep my thoughts private",
                    "I share when the moment feels right",
                    "I communicate openly and often",
                ),
            ),
            PersonalityQuestion(
                "q2",
                "Communication",
                "How do you prefer to discuss important decisions?",
                cls._scale_options(
                    "Communication",
                    "After plenty of private reflection",
                    "Through a focused, scheduled conversation",
                    "Immediately and interactively",
                ),
            ),
            PersonalityQuestion(
                "q3",
                "Emotional Intelligence",
                "How aware are you of your emotional patterns?",
                cls._scale_options(
                    "Emotional Intelligence",
                    "I rarely examine my emotions",
                    "I notice emotions but can improve",
                    "I understand and regulate emotions well",
                ),
            ),
            PersonalityQuestion(
                "q4",
                "Trust",
                "How comfortable are you relying on a partner?",
                cls._scale_options(
                    "Trust",
                    "I strongly prefer independence",
                    "I trust cautiously over time",
                    "I rely on and trust a partner freely",
                ),
            ),
            PersonalityQuestion(
                "q5",
                "Romantic Expression",
                "How often do you initiate romantic gestures?",
                cls._scale_options(
                    "Romantic Expression",
                    "Rarely; love is shown through actions",
                    "Occasionally and intentionally",
                    "Frequently and enthusiastically",
                ),
            ),
            PersonalityQuestion(
                "q6",
                "Conflict Resolution",
                "How do you usually handle disagreement?",
                cls._scale_options(
                    "Conflict Resolution",
                    "I need distance before discussing it",
                    "I prefer a calm, structured discussion",
                    "I address issues directly and promptly",
                ),
            ),
            PersonalityQuestion(
                "q7",
                "Social Preferences",
                "Which social setting feels most energizing?",
                cls._scale_options(
                    "Social Preferences",
                    "Quiet time with one or two people",
                    "Small gatherings with familiar people",
                    "Large, lively social events",
                ),
            ),
            PersonalityQuestion(
                "q8",
                "Social Preferences",
                "How much alone time do you need?",
                cls._scale_options(
                    "Social Preferences",
                    "Most of my free time",
                    "A balance of alone and shared time",
                    "Very little; I prefer being with others",
                ),
            ),
            PersonalityQuestion(
                "q9",
                "Lifestyle",
                "How structured should a typical week be?",
                cls._scale_options(
                    "Lifestyle",
                    "Mostly spontaneous",
                    "A flexible plan with room to adjust",
                    "Carefully planned and consistent",
                ),
            ),
            PersonalityQuestion(
                "q10",
                "Lifestyle",
                "How important is an active, adventurous lifestyle?",
                cls._scale_options(
                    "Lifestyle",
                    "I prefer comfort and routine",
                    "I enjoy occasional new experiences",
                    "I seek activity and adventure regularly",
                ),
            ),
            PersonalityQuestion(
                "q11",
                "Future Goals",
                "How strongly do you plan your long-term future?",
                cls._scale_options(
                    "Future Goals",
                    "I take life as it comes",
                    "I set flexible major goals",
                    "I plan milestones in detail",
                ),
            ),
            PersonalityQuestion(
                "q12",
                "Future Goals",
                "How much priority do shared life goals have?",
                cls._scale_options(
                    "Future Goals",
                    "I prefer each person to follow separate goals",
                    "I value alignment while keeping individuality",
                    "Shared goals are central to my relationship",
                ),
            ),
        )

    def get_questions(self) -> Tuple[PersonalityQuestion, ...]:
        """Return all structured questions."""
        return self.questions

    def get_question(self, question_id: str) -> PersonalityQuestion:
        """Return one question by ID.

        Raises:
            KeyError: If the question ID is not present.
        """
        if not isinstance(question_id, str):
            raise TypeError("Question ID must be a string.")
        try:
            return self._questions_by_id[question_id]
        except KeyError as exc:
            raise KeyError(
                f"Unknown personality question ID: {question_id}"
            ) from exc

    def validate_answers(
        self,
        answers: Mapping[str, str],
        person_name: str = "Person",
    ) -> Tuple[str, ...]:
        """Validate and return missing required question IDs.

        Raises:
            TypeError: If the answer collection or a question ID/value is invalid.
            ValueError: If an answer value is unknown for a question.
        """
        if not isinstance(person_name, str) or not person_name.strip():
            raise ValueError("Person name must be a non-empty string.")
        if not isinstance(answers, Mapping):
            raise TypeError(f"{person_name} answers must be a mapping.")

        missing = tuple(
            question.question_id
            for question in self.questions
            if question.question_id not in answers
        )
        for question_id, answer in answers.items():
            if not isinstance(question_id, str):
                raise TypeError("Personality answer keys must be strings.")
            if question_id not in self._questions_by_id:
                raise ValueError(
                    f"Unknown answer key for {person_name}: {question_id}"
                )
            if not isinstance(answer, str):
                raise TypeError(
                    f"Answer for {question_id} must be an option value string."
                )

            valid_values = {
                option.value for option in self._questions_by_id[
                    question_id
                ].options
            }
            if answer not in valid_values:
                raise ValueError(
                    f"Invalid answer for {question_id}: {answer}"
                )

        return missing

    def _average_trait_score(
        self,
        trait: str,
        answers: Mapping[str, str],
    ) -> float:
        """Average weighted trait values across the person's answers."""
        values = []
        for question in self.questions:
            answer_value = answers[question.question_id]
            for option in question.options:
                if option.value == answer_value:
                    weight = option.weights.get(trait)
                    if weight is not None:
                        values.append(weight)
                    break
        if not values:
            return 3.0
        return sum(values) / len(values)

    def calculate_trait_scores(
        self,
        person1_answers: Mapping[str, str],
        person2_answers: Mapping[str, str],
    ) -> Dict[str, int]:
        """Calculate a 0--100 compatibility percentage for every trait."""
        missing1 = self.validate_answers(person1_answers, "Person 1")
        missing2 = self.validate_answers(person2_answers, "Person 2")
        if missing1 or missing2:
            missing = tuple(dict.fromkeys(missing1 + missing2))
            raise ValueError(
                "Missing personality answers: " + ", ".join(missing)
            )

        trait_scores: Dict[str, int] = {}
        for trait in self.TRAITS:
            score1 = self._average_trait_score(
                trait, person1_answers
            )
            score2 = self._average_trait_score(
                trait, person2_answers
            )
            similarity = 1.0 - (abs(score1 - score2) / 4.0)
            trait_scores[trait] = max(
                0, min(100, round(similarity * 100))
            )
        return trait_scores

    def calculate_score(
        self,
        person1_answers: Mapping[str, str],
        person2_answers: Mapping[str, str],
    ) -> int:
        """Calculate the overall 0--100 personality compatibility score."""
        trait_scores = self.calculate_trait_scores(
            person1_answers, person2_answers
        )
        if not trait_scores:
            return 0
        return round(sum(trait_scores.values()) / len(trait_scores))

    def identify_matching_traits(
        self,
        person1_answers: Mapping[str, str],
        person2_answers: Mapping[str, str],
    ) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
        """Identify matching and meaningfully different traits."""
        matching = []
        differing = []

        for trait in self.TRAITS:
            score1 = self._average_trait_score(trait, person1_answers)
            score2 = self._average_trait_score(trait, person2_answers)
            difference = abs(score1 - score2)
            if difference <= (1.0 - self.MATCH_THRESHOLD) * 4.0:
                matching.append(trait)
            elif difference >= self.DIFFERENCE_THRESHOLD:
                differing.append(trait)

        return tuple(matching), tuple(differing)

    def generate_insights(
        self,
        trait_scores: Mapping[str, int],
        matching_traits: Sequence[str],
        differing_traits: Sequence[str],
    ) -> Tuple[str, ...]:
        """Generate personalized, deterministic relationship insights."""
        if not trait_scores:
            return ("Complete both profiles to receive relationship insights.",)

        insights = []
        if matching_traits:
            strengths = ", ".join(matching_traits[:3])
            insights.append(
                f"Your strongest alignment is in {strengths}, "
                "which gives you a natural foundation for connection."
            )

        if differing_traits:
            areas = ", ".join(differing_traits[:3])
            insights.append(
                f"Discuss expectations around {areas} openly; "
                "your differences can become strengths with mutual awareness."
            )

        weakest = min(trait_scores, key=lambda trait: trait_scores[trait])
        weakest_score = trait_scores[weakest]
        if weakest_score < 60:
            insights.append(
                f"{weakest} has the greatest room for growth. "
                "Agree on small, realistic practices and revisit them regularly."
            )
        else:
            insights.append(
                "Your overall trait profile is balanced; use regular check-ins "
                "to preserve empathy and shared goals."
            )

        return tuple(insights)

    def calculate_compatibility(
        self,
        person1_answers: Mapping[str, str],
        person2_answers: Mapping[str, str],
        person1_name: str = "Person 1",
        person2_name: str = "Person 2",
    ) -> PersonalityCompatibilityResult:
        """Calculate a complete, comprehensive compatibility result."""
        if not isinstance(person1_name, str) or not person1_name.strip():
            raise ValueError("Person 1 name must be a non-empty string.")
        if not isinstance(person2_name, str) or not person2_name.strip():
            raise ValueError("Person 2 name must be a non-empty string.")

        missing1 = self.validate_answers(person1_answers, person1_name)
        missing2 = self.validate_answers(person2_answers, person2_name)
        if missing1 or missing2:
            missing = tuple(dict.fromkeys(missing1 + missing2))
            raise ValueError(
                "Missing personality answers: " + ", ".join(missing)
            )

        trait_scores = self.calculate_trait_scores(
            person1_answers, person2_answers
        )
        matching, differing = self.identify_matching_traits(
            person1_answers, person2_answers
        )
        insights = self.generate_insights(
            trait_scores, matching, differing
        )
        overall = round(
            sum(trait_scores.values()) / len(trait_scores)
        )

        return PersonalityCompatibilityResult(
            score=overall,
            trait_scores=trait_scores,
            matching_traits=matching,
            differing_traits=differing,
            insights=insights,
        )