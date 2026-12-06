"""Unit tests for normalizer utilities."""
from diff_pos_menus.utils.normalizer import (
    is_empty_value,
    normalize_numeric,
    normalize_str,
    values_are_equal,
)


def test_is_empty_value():
    assert is_empty_value(None) is True
    assert is_empty_value("") is True
    assert is_empty_value("   ") is True
    assert is_empty_value(float("nan")) is True
    assert is_empty_value("Edamame") is False
    assert is_empty_value(0) is False
    assert is_empty_value(0.0) is False


def test_normalize_str():
    assert normalize_str(None) == ""
    assert normalize_str("  Spicy Tuna  ") == "Spicy Tuna"
    assert normalize_str(1.0) == "1"
    assert normalize_str(15.5) == "15.5"


def test_normalize_numeric():
    assert normalize_numeric("$12.50") == 12.5
    assert normalize_numeric("  5.95 ") == 5.95
    assert normalize_numeric(10) == 10.0
    assert normalize_numeric("invalid") is None
    assert normalize_numeric(None) is None


def test_values_are_equal():
    # Empty equivalence
    assert values_are_equal(None, "") is True
    assert values_are_equal("", float("nan")) is True
    assert values_are_equal(None, float("nan")) is True

    # Numeric equivalence
    assert values_are_equal(12.5, 12.50) is True
    assert values_are_equal("$12.50", 12.5) is True
    assert values_are_equal("12.5", "12.50") is True
    assert values_are_equal("1", 1.0) is True

    # Differences
    assert values_are_equal(12.5, 11.5) is False
    assert values_are_equal("Tuna", "Salmon") is False
    assert values_are_equal("Each", None) is False
