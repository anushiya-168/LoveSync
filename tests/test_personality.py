import pytest

from core.personality import (
    AnswerOption,
    PersonalityCompatibilityResult,
    PersonalityMatcher,
    PersonalityQuestion,
)


@pytest.fixture
def matcher():
    return PersonalityMatcher()


@pytest.fixture
def balanced_answers(matcher):
    return {
        question.question_id: "medium"
        for question in matcher.get_questions()
    }


def test_catalog_has_at_least_twelve_structured_questions(matcher):
    questions = matcher.get_questions()

    assert len(questions) >= 12
    assert all(isinstance(question, PersonalityQuestion) for question in questions)
    assert all(question.prompt for question in questions)
    assert all(question.options for question in questions)
    assert all(
        isinstance(option, AnswerOption)
        and option.value
        and option.label
        and option.weights
        for question in questions
        for option in question.options
    )


def test_all_required_traits_are_represented(matcher):
    represented = {question.trait for question in matcher.get_questions()}

    for trait in matcher.TRAITS:
        assert trait in represented


def test_identical_answers_score_one_hundred(matcher, balanced_answers):
    score = matcher.calculate_score(balanced_answers, dict(balanced_answers))

    assert score == 100


def test_result_is_complete_and_uses_expected_types(
    matcher, balanced_answers
):
    result = matcher.calculate_compatibility(
        balanced_answers,
        dict(balanced_answers),
        "Alex",
        "Jordan",
    )

    assert isinstance(result, PersonalityCompatibilityResult)
    assert 0 <= result.score <= 100
    assert set(result.trait_scores) == set(matcher.TRAITS)
    assert all(0 <= value <= 100 for value in result.trait_scores.values())
    assert result.matching_traits
    assert result.insights
    assert result["score"] == result.score


def test_opposite_answers_have_low_score(matcher):
    low_answers = {
        question.question_id: "low"
        for question in matcher.get_questions()
    }
    high_answers = {
        question.question_id: "high"
        for question in matcher.get_questions()
    }

    score = matcher.calculate_score(low_answers, high_answers)

    assert score < 50
    assert matcher.calculate_score(low_answers, high_answers) == score


def test_matching_and_differing_traits_are_identified(matcher):
    person1 = {
        question.question_id: "low"
        for question in matcher.get_questions()
    }
    person2 = dict(person1)

    matching, differing = matcher.identify_matching_traits(
        person1, person2
    )
    assert set(matching) == set(matcher.TRAITS)
    assert differing == ()

    person2 = {
        question.question_id: "high"
        if question.trait in {"Communication", "Trust"}
        else "low"
        for question in matcher.get_questions()
    }
    matching, differing = matcher.identify_matching_traits(
        person1, person2
    )
    assert "Communication" not in matching
    assert "Trust" not in matching
    assert set(differing).issuperset({"Communication", "Trust"})


def test_missing_answers_raise_value_error(matcher, balanced_answers):
    incomplete = dict(balanced_answers)
    del incomplete["q1"]

    with pytest.raises(ValueError, match="Missing personality answers"):
        matcher.calculate_compatibility(incomplete, balanced_answers)


def test_unknown_answer_key_raises_value_error(matcher, balanced_answers):
    invalid = dict(balanced_answers)
    invalid["unknown"] = "medium"

    with pytest.raises(ValueError, match="Unknown answer key"):
        matcher.calculate_score(invalid, balanced_answers)


def test_invalid_answer_value_raises_value_error(matcher, balanced_answers):
    invalid = dict(balanced_answers)
    invalid["q1"] = "always"

    with pytest.raises(ValueError, match="Invalid answer"):
        matcher.calculate_score(invalid, balanced_answers)


@pytest.mark.parametrize("invalid_answers", [None, [], "q1=low", 42])
def test_answer_collection_must_be_a_mapping(
    matcher, invalid_answers
):
    with pytest.raises(TypeError, match="mapping"):
        matcher.calculate_score(invalid_answers, {})


@pytest.mark.parametrize("invalid_name", ["", "   ", None, 123])
def test_result_names_must_be_valid_strings(
    matcher, balanced_answers, invalid_name
):
    with pytest.raises((TypeError, ValueError)):
        matcher.calculate_compatibility(
            balanced_answers,
            balanced_answers,
            invalid_name,
            "Jordan",
        )


def test_get_question_rejects_unknown_id(matcher):
    with pytest.raises(KeyError):
        matcher.get_question("missing")


def test_custom_question_validation():
    question = PersonalityQuestion(
        question_id="custom",
        trait="Trust",
        prompt="Are you trusting?",
        options=(
            AnswerOption("low", "Low", {"Trust": 1.0}),
            AnswerOption("high", "High", {"Trust": 5.0}),
        ),
    )
    custom_matcher = PersonalityMatcher([question])

    assert custom_matcher.calculate_score(
        {"custom": "low"}, {"custom": "low"}
    ) == 100