"""Data normalization utilities for POS menu comparison.

================================================================================
WHY DATA NORMALIZATION IS CRITICAL FOR SPREADSHEET DIFFING:
--------------------------------------------------------------------------------
When comparing Excel spreadsheets exported by third-party POS systems (like KwickPOS)
or edited by humans, raw literal equality (`val1 == val2`) frequently produces
"false positives" (detecting changes where none exist from a business standpoint):

1. Empty Representation Heterogeneity:
   In Python/pandas, an "empty" cell can manifest as:
   - `None` (Python NoneType)
   - `float('nan')` (IEEE floating-point Not-a-Number)
   - `pd.NA` (Pandas nullable type)
   - `""` (Empty string)
   - `"   "` (Whitespace-only string)
   Under strict equality, `None != ""` and `float('nan') != float('nan')`.
   Our normalizer treats all of these uniformly as an "empty" value.

2. Numeric Formatting & Type Coercion:
   - Currency: User enters "$12.50" in one file and raw numeric `12.5` in another.
   - Integer Floats: Excel often converts integer IDs or counts to floats (`1.0` vs `1`).
   - Floating-Point Precision: `0.1 + 0.2` in binary floating point is `0.30000000000000004`.
     A small epsilon tolerance (e.g. 1e-5) prevents minute binary float quirks from
     triggering false diff alerts.

3. Leading & Trailing Whitespace:
   POS databases frequently accumulate accidental trailing spaces on menu item
   names (e.g., `"Spring Rolls "` vs `"Spring Rolls"`). Normalizing strips these.
================================================================================
"""

import math
from typing import Any

import pandas as pd


def is_empty_value(val: Any) -> bool:
    """
    Determine if a value is effectively empty from a business logic standpoint.

    Returns True if `val` is:
    - None
    - math.nan or pd.isna
    - A string consisting solely of whitespace
    Otherwise returns False.

    Args:
        val: Any cell value from pandas DataFrame (object, str, float, etc.)
    """
    if val is None:
        return True
    if isinstance(val, float) and (math.isnan(val) or pd.isna(val)):
        return True
    if pd.isna(val):
        return True
    return bool(isinstance(val, str) and val.strip() == "")


def normalize_str(val: Any) -> str:
    """
    Normalize any cell value into a clean, canonical string.

    Rules applied:
    1. If the value is empty (None, NaN, whitespace), return empty string `""`.
    2. If the value is a float representing an exact integer (e.g., `5.0`),
       convert it to an integer string (`"5"`). This prevents Excel's habit
       of exporting integer IDs or quantities as floats from causing mismatches.
    3. Strip all leading and trailing whitespace.

    Args:
        val: Raw cell value.

    Returns:
        Canonical stripped string.
    """
    if is_empty_value(val):
        return ""
    # Convert floats that represent integers (e.g. 1.0 -> '1')
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def normalize_numeric(val: Any) -> float | None:
    """
    Attempt to extract a clean floating-point number from a cell value.

    Handles:
    - Pure ints and floats directly (`12` -> `12.0`).
    - Strings containing currency formatting: `"$1,250.50"` -> `1250.50`.
    - Returns None if the value cannot be parsed as a number or is empty.

    Args:
        val: Cell value.

    Returns:
        float representation if numeric, otherwise None.
    """
    if is_empty_value(val):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        # Strip currency symbols, thousand separators (commas), and whitespace
        cleaned = val.replace("$", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def values_are_equal(v1: Any, v2: Any, numeric_tolerance: float = 1e-5) -> bool:
    """
    Compare two cell values for semantic business equality.

    Comparison Priority:
    1. Empty Check:
       If both values are empty (None, NaN, blank string), they are considered EQUAL.
       If one is empty and the other is not, they are NOT EQUAL.
    2. Numeric Equivalence:
       If both values can be parsed as numbers (e.g. `"$12.00"` and `12.0`),
       compare them with a floating-point tolerance `|v1 - v2| <= numeric_tolerance`.
    3. Text Equivalence:
       Compare their normalized (trimmed) string representations.

    Args:
        v1: Value from baseline menu (File 1).
        v2: Value from updated menu (File 2).
        numeric_tolerance: Maximum allowable difference for float comparison (default 1e-5).

    Returns:
        True if values are semantically identical, False if they represent a real change.
    """
    empty1 = is_empty_value(v1)
    empty2 = is_empty_value(v2)

    # If both cells are effectively blank, no change occurred
    if empty1 and empty2:
        return True
    # If one is blank and one contains data, a change definitely occurred
    if empty1 != empty2:
        return False

    # Check if both can be evaluated numerically (e.g., "$10" vs 10.00)
    num1 = normalize_numeric(v1)
    num2 = normalize_numeric(v2)
    if num1 is not None and num2 is not None:
        return abs(num1 - num2) <= numeric_tolerance

    # Fallback to normalized string comparison
    return normalize_str(v1) == normalize_str(v2)
