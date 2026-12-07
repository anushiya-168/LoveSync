import pytest

from core.calculator import LoveCalculator


def test_calculate_score_is_deterministic_and_order_independent():
    calculator = LoveCalculator()

    forward = calculator.calculate_score("Alice", "Bob")
    reverse = calculator.calculate_score("Bob", "Alice")
    repeated = calculator.calculate_score("Alice", "Bob")

    assert forward == repeated
    assert forward == reverse
    assert 0 <= forward <= 100


def test_normalization_makes_names_case_and_whitespace_insensitive():
    assert LoveCalculator.normalize_name("  ALIce   Smith ") == "alice smith"
    assert LoveCalculator.calculate_score(
        "  ALIce   Smith ", "BOB"
    ) == LoveCalculator.calculate_score("Alice Smith", "bob")


def test_calculate_returns_complete_result():
    result = LoveCalculator.calculate_compatibility("Alice", "Bob")

    assert set(result) == {"names", "score", "category", "message"}
    assert isinstance(result["score"], int)
    assert isinstance(result["category"], str)
    assert "Alice" in str(result["message"])
    assert "Bob" in str(result["message"])


@pytest.mark.parametrize(
    ("score", "category"),
    [
        (0, "Low Compatibility"),
        (39, "Low Compatibility"),
        (40, "Fair Match"),
        (59, "Fair Match"),
        (60, "Good Match"),
        (74, "Good Match"),
        (75, "Excellent Match"),
        (89, "Excellent Match"),
        (90, "Soulmate Match"),
        (100, "Soulmate Match"),
    ],
)
def test_category_boundaries(score, category):
    assert LoveCalculator.get_category(score) == category


@pytest.mark.parametrize("invalid_name", [None, 123, ["Alice"]])
def test_non_string_names_raise_type_error(invalid_name):
    with pytest.raises(TypeError, match="string"):
        LoveCalculator.calculate_score(invalid_name, "Bob")


@pytest.mark.parametrize("invalid_name", ["", "   ", "\t\n"])
def test_empty_names_raise_value_error(invalid_name):
    with pytest.raises(ValueError, match="empty"):
        LoveCalculator.calculate_score(invalid_name, "Bob")


def test_name_length_is_limited():
    with pytest.raises(ValueError, match="100"):
        LoveCalculator.calculate_score("A" * 101, "Bob")


def test_invalid_score_raises():
    with pytest.raises(TypeError):
        LoveCalculator.get_category("75")
    with pytest.raises(ValueError):
        LoveCalculator.get_category(101)