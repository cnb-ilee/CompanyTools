"""Domain models for POS menu diffing and report representation.

================================================================================
ARCHITECTURE & DESIGN PATTERNS:
--------------------------------------------------------------------------------
This module defines the typed domain models for the menu comparison engine using
Pydantic (BaseModel) and Python standard library Enums.

Key Architectural Principles:
1. Type Safety & Validation:
   Using Pydantic models ensures that all data flowing between the parser,
   comparison engine, Streamlit UI, and Excel reporter adheres to strict schemas.

2. Immutability & Predictability:
   The diff results are structured as a clean hierarchical tree:
     MenuDiffResult (Top-level container for the whole comparison)
       ├── metadata (file names, settings, global change counts)
       └── sheets: dict[str, SheetDiff] (One per Excel sheet: Items, Categories, etc.)
             ├── column lists & detected primary keys
             ├── SheetSummary (aggregate counters: added, removed, modified, unchanged)
             └── row_diffs: list[RowDiff] (Individual row-level comparison records)
                   ├── primary_key (composite key dict, e.g. {'Item Name': 'Burger'})
                   ├── status (DiffStatus: ADDED, REMOVED, MODIFIED, UNCHANGED)
                   ├── field_diffs: list[FieldDiff] (Atomic changes per modified field)
                   ├── old_data (Snapshot of baseline row values)
                   └── new_data (Snapshot of updated row values)

3. Separation of Concerns:
   These models are purely data containers and domain logic helpers. They know
   nothing about Streamlit UI components or openpyxl Excel formatting, keeping
   them highly reusable across CLI, web, or backend microservice contexts.
================================================================================
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DiffStatus(str, Enum):
    """
    Enumeration representing the comparison status of an entity/row.

    Inheriting from `(str, Enum)` gives two major benefits:
    1. String serialization: `DiffStatus.ADDED == "ADDED"` evaluates to True.
    2. Easy JSON/dict export and direct display in UI widgets without `.value`.
    """

    ADDED = "ADDED"        # Entity exists only in the new/updated menu
    REMOVED = "REMOVED"    # Entity exists only in the original/baseline menu
    MODIFIED = "MODIFIED"  # Entity exists in both, but one or more attributes differ
    UNCHANGED = "UNCHANGED"  # Entity exists in both with identical normalized values


class FieldDiff(BaseModel):
    """
    Represents an atomic field-level change within a modified row.

    Attributes:
        field_name: The column/attribute name that changed (e.g., 'Price', 'Printer').
        old_value: The value from the baseline (original) menu file.
        new_value: The value from the updated (new) menu file.
    """

    field_name: str
    old_value: Any = None
    new_value: Any = None

    def format_change(self) -> str:
        """
        Produce a human-readable representation of this specific field delta.
        Example: "Price: '10.0' -> '12.5'"
        """
        old_str = "" if self.old_value is None else str(self.old_value)
        new_str = "" if self.new_value is None else str(self.new_value)
        return f"{self.field_name}: '{old_str}' -> '{new_str}'"


class RowDiff(BaseModel):
    """
    Represents the complete diff outcome for a single table row (e.g. one menu item).

    Attributes:
        primary_key: Dictionary of column-to-value identifying the item.
                     For Items: {"Item Name": "Cheeseburger", "Category": "Burgers"}.
        status: The classified diff state (ADDED, REMOVED, MODIFIED, UNCHANGED).
        field_diffs: If MODIFIED, the list of fields that changed.
        old_data: Raw dictionary of column->value from the baseline menu.
        new_data: Raw dictionary of column->value from the updated menu.
    """

    primary_key: dict[str, str]
    status: DiffStatus
    field_diffs: list[FieldDiff] = Field(default_factory=list)
    old_data: dict[str, Any] = Field(default_factory=dict)
    new_data: dict[str, Any] = Field(default_factory=dict)

    @property
    def pk_display(self) -> str:
        """
        Convenience property returning a formatted string of the primary key.
        Example: "Item Name: Cheeseburger | Category: Burgers"
        Useful for labels, search queries, and sorting.
        """
        return " | ".join(f"{k}: {v}" for k, v in self.primary_key.items())

    @property
    def changes_summary(self) -> str:
        """
        Produces a concise one-line summary describing what happened to this row.
        - For ADDED: "Item Added"
        - For REMOVED: "Item Removed"
        - For UNCHANGED: "No Changes"
        - For MODIFIED: "Price: '10' -> '12'; Kitchen: 'K1' -> 'K2'"
        """
        if self.status == DiffStatus.ADDED:
            return "Item Added"
        if self.status == DiffStatus.REMOVED:
            return "Item Removed"
        if self.status == DiffStatus.UNCHANGED:
            return "No Changes"
        return "; ".join(f.format_change() for f in self.field_diffs)


class SheetSummary(BaseModel):
    """
    Statistical aggregates for a single sheet comparison.

    These numerical counts power the summary dashboard table, status metric cards,
    and progress indicators in both the CLI and Streamlit GUI.
    """

    total_old: int = 0    # Total active rows in original menu sheet
    total_new: int = 0    # Total active rows in updated menu sheet
    added: int = 0        # Count of newly created rows
    removed: int = 0      # Count of deleted rows
    modified: int = 0     # Count of changed rows
    unchanged: int = 0    # Count of unaltered rows

    @property
    def total_changes(self) -> int:
        """Total number of rows with any detected delta (added + removed + modified)."""
        return self.added + self.removed + self.modified


class SheetDiff(BaseModel):
    """
    Complete comparison results for a single category/sheet (e.g. 'Items', 'Modifier Groups').

    Attributes:
        sheet_name: The name of the Excel worksheet (e.g. "Items").
        primary_key_cols: The column name(s) used to match corresponding rows across files.
        all_columns: The unified sequence of all columns across both files.
        columns_only_in_old: Schema columns that existed in File 1 but were dropped in File 2.
        columns_only_in_new: Schema columns that were introduced in File 2.
        row_diffs: Comprehensive list of RowDiff objects for every item analyzed.
        summary: Statistical change counts for this sheet.
    """

    sheet_name: str
    primary_key_cols: list[str]
    all_columns: list[str]
    columns_only_in_old: list[str] = Field(default_factory=list)
    columns_only_in_new: list[str] = Field(default_factory=list)
    row_diffs: list[RowDiff]
    summary: SheetSummary


class MenuDiffResult(BaseModel):
    """
    Top-level envelope containing the complete comparison across all sheets in two workbooks.

    Attributes:
        file1_name: Display label or file name for the baseline menu.
        file2_name: Display label or file name for the updated menu.
        exclude_kwickpos_id: Whether internal ID columns were excluded to avoid false positives.
        sheets: Mapping of sheet names to their respective SheetDiff results.
    """

    file1_name: str
    file2_name: str
    exclude_kwickpos_id: bool = True
    sheets: dict[str, SheetDiff] = Field(default_factory=dict)

    @property
    def total_changes(self) -> int:
        """Calculates the sum of all changes (additions, deletions, modifications) across all sheets."""
        return sum(s.summary.total_changes for s in self.sheets.values())
