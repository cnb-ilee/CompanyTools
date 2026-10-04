"""Data normalization utilities for POS menu comparison."""

import math
from typing import Any

import pandas as pd


def is_empty_value(val: Any) -> bool:
    """Check if a value is effectively empty (None, NaN, or whitespace-only string)."""
    if val is None:
        return True
    if isinstance(val, float) and (math.isnan(val) or pd.isna(val)):
        return True
    if pd.isna(val):
        return True
    if isinstance(val, str) and val.strip() == "":
        return True
    return False


def normalize_str(val: Any) -> str:
    """Normalize string values by stripping whitespace and canonicalizing empty values."""
    if is_empty_value(val):
        return ""
    # Convert floats that represent integers (e.g. 1.0 -> '1')
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def normalize_numeric(val: Any) -> float | None:
    """Attempt to parse a numeric value, returning float or None."""
    if is_empty_value(val):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        cleaned = val.replace("$", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def values_are_equal(v1: Any, v2: Any, numeric_tolerance: float = 1e-5) -> bool:
    """
    Compare two values for business equality.
    - Both empty -> equal
    - Both numeric -> equal if within numeric_tolerance
    - Strings -> equal if stripped strings match case-sensitively
    """
    empty1 = is_empty_value(v1)
    empty2 = is_empty_value(v2)

    if empty1 and empty2:
        return True
    if empty1 != empty2:
        return False

    # Check numeric equivalence
    num1 = normalize_numeric(v1)
    num2 = normalize_numeric(v2)
    if num1 is not None and num2 is not None:
        return abs(num1 - num2) <= numeric_tolerance

    # String comparison
    return normalize_str(v1) == normalize_str(v2)
