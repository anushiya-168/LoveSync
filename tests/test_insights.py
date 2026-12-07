from datetime import date

import pytest

from core.calculator import LoveCalculator
from core.insights import RelationshipInsights, RelationshipInsightsResult
from core.personality import PersonalityMatcher
from core.zodiac import ZodiacMatcher


@pytest.fixture
def engine_results():
    love = LoveCalculator.calculate("Alex", "Jordan")
    answers1 = {
        question.question_id: "medium"
        for question in PersonalityMatcher().get_questions()
    }
    answers2 = dict(answers1)
    personality = PersonalityMatcher().calculate_compatibility(
        answers1, answers2, "Alex", "Jordan"
    )
    zodiac = ZodiacMatcher.calculate_compatibility(
        date(1990, 3, 21), date(1992, 7, 23)
    )
    return love, personality, zodiac


def test_combines_all_engine_results(engine_results):
    love, personality, zodiac = engine_results
    result = RelationshipInsights().analyze(
        love, personality, zodiac, ("Alex", "Jordan")
    )

    assert isinstance(result, RelationshipInsightsResult)
    assert result.engine_scores == {
        "love": love["score"],
        "personality": personality.score,
        "zodiac": zodiac.score,
    }
    assert result.overall_score == round(
        sum(result.engine_scores.values()) / 3
    )
    assert result.strongest_areas
    assert result.suggestions
    assert result.positive_insights
    assert result.neutral_insights
    assert result.improvement_insights
    assert "scientifically" in result.disclaimer


def test_supports_engine_dataclasses_and_mapping_results(engine_results):
    love, personality, zodiac = engine_results
    converted = RelationshipInsights().analyze(
        love,
        personality.to_dict(),
        zodiac.to_dict(),
    )

    assert converted.overall_score is not None
    assert not converted.missing_engines


def test_missing_engine_is_reported_and_excluded_from_average(engine_results):
    love, _, zodiac = engine_results
    result = RelationshipInsights().analyze(love, None, zodiac)

    assert result.missing_engines == ("personality",)
    assert result.overall_score == round((love["score"] + zodiac.score) / 2)
    assert any("personality" in insight for insight in result.improvement_insights)
    assert "partial" in result.summary


def test_all_missing_results_return_clear_unavailable_report():
    result = RelationshipInsights().analyze(None, None, None)

    assert result.overall_score is None
    assert result.missing_engines == ("love", "personality", "zodiac")
    assert "No compatibility results" in result.summary
    assert result.suggestions


@pytest.mark.parametrize(
    ("invalid_result", "error"),
    [
        ([], TypeError),
        ({"category": "Good"}, ValueError),
        ({"score": True}, TypeError),
        ({"score": 101}, ValueError),
        ({"score": -1}, ValueError),
    ],
)
def test_invalid_love_results_raise_clear_errors(invalid_result, error):
    with pytest.raises(error):
        RelationshipInsights().analyze(invalid_result, None, None)


def test_invalid_personality_detail_is_rejected():
    invalid = {
        "score": 80,
        "trait_scores": {"Trust": 101},
        "matching_traits": [],
        "differing_traits": [],
    }

    with pytest.raises(ValueError, match="between 0 and 100"):
        RelationshipInsights().analyze(None, invalid, None)


def test_invalid_zodiac_detail_is_rejected():
    invalid = {
        "score": 80,
        "strengths": "not-a-sequence-of-insights",
        "challenges": [],
    }

    with pytest.raises(TypeError, match="strengths"):
        RelationshipInsights().analyze(None, None, invalid)


def test_preference_differences_create_personalized_suggestions():
    personality = {
        "score": 50,
        "trait_scores": {"Communication": 50},
        "matching_traits": [],
        "differing_traits": ["Communication", "Lifestyle"],
        "insights": [],
    }

    result = RelationshipInsights().analyze(
        None, personality, None, ("Mina", "Sam")
    )

    assert result.preference_differences == ("Communication", "Lifestyle")
    assert any("Mina and Sam" in suggestion for suggestion in result.suggestions)
    assert any(
        "communication" in suggestion.lower()
        for suggestion in result.suggestions
    )
    assert result.improvement_insights


def test_zodiac_details_inform_strengths_and_differences(engine_results):
    _, _, zodiac = engine_results
    result = RelationshipInsights().analyze(None, None, zodiac)

    assert result.strongest_areas
    assert any(
        "shared fire energy" in area.lower()
        for area in result.strongest_areas
    )
    assert result.preference_differences


def test_result_is_deterministic_and_dashboard_serializable(engine_results):
    first = RelationshipInsights().analyze(*engine_results)
    second = RelationshipInsights().analyze(*engine_results)

    assert first == second
    payload = first.to_dict()
    assert payload["overall_score"] == first.overall_score
    assert isinstance(payload["suggestions"], list)
    assert isinstance(payload["engine_scores"], dict)


@pytest.mark.parametrize(
    ("names", "error"),
    [
        ("Alex", TypeError),
        (("Alex",), ValueError),
        (("Alex", ""), ValueError),
        ((None, "Jordan"), ValueError),
    ],
)
def test_invalid_display_names_are_rejected(names, error):
    with pytest.raises(error):
        RelationshipInsights().analyze(None, None, None, names)
