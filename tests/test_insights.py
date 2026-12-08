from datetime import date

import pytest

from core.calculator import LoveCalculator
from core.insights import RelationshipInsights, RelationshipInsightsResult
from core.personality import PersonalityMatcher


_RASI_COMPARISON = {
    "first": {"janma_rasi": "Mesham"},
    "second": {"janma_rasi": "Meenam"},
}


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
    return love, personality, _RASI_COMPARISON


def test_combines_all_engine_results(engine_results):
    love, personality, rasi_comparison = engine_results
    result = RelationshipInsights().analyze(
        love, personality, rasi_comparison, ("Alex", "Jordan")
    )

    assert isinstance(result, RelationshipInsightsResult)
    assert result.engine_scores == {
        "love": love["score"],
        "personality": personality.score,
    }
    assert result.overall_score == round(
        sum(result.engine_scores.values()) / 2
    )
    assert result.strongest_areas
    assert result.suggestions
    assert result.positive_insights
    assert result.neutral_insights
    assert result.improvement_insights
    assert "no traditional vedic compatibility score" in (
        result.disclaimer.casefold()
    )


def test_supports_engine_dataclasses_and_mapping_results(engine_results):
    love, personality, rasi_comparison = engine_results
    converted = RelationshipInsights().analyze(
        love,
        personality.to_dict(),
        rasi_comparison,
    )

    assert converted.overall_score is not None
    assert not converted.missing_engines


def test_missing_engine_is_reported_and_excluded_from_average(engine_results):
    love, _, rasi_comparison = engine_results
    result = RelationshipInsights().analyze(love, None, rasi_comparison)

    assert result.missing_engines == ("personality",)
    assert result.overall_score == love["score"]
    assert any("personality" in insight for insight in result.improvement_insights)
    assert "partial" in result.summary


def test_all_missing_results_return_clear_unavailable_report():
    result = RelationshipInsights().analyze(None, None, None)

    assert result.overall_score is None
    assert result.missing_engines == ("love", "personality")
    assert "No name or personality scores" in result.summary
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


def test_invalid_janma_rasi_detail_is_rejected():
    invalid = {"first": {"janma_rasi": "Aries"}}

    with pytest.raises(ValueError, match="invalid Janma Rasi"):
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


def test_janma_rasi_is_reported_without_a_compatibility_score(engine_results):
    _, _, rasi_comparison = engine_results
    result = RelationshipInsights().analyze(None, None, rasi_comparison)

    assert result.engine_scores == {}
    assert result.overall_score is None
    assert any(
        "Mesham and Meenam" in insight
        and "No traditional"
        in insight
        and "porutham score or full Kundali match" in insight
        for insight in result.neutral_insights
    )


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
