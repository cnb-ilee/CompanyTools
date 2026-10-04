"""Domain models for POS menu diffing."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DiffStatus(str, Enum):
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    MODIFIED = "MODIFIED"
    UNCHANGED = "UNCHANGED"


class FieldDiff(BaseModel):
    field_name: str
    old_value: Any = None
    new_value: Any = None

    def format_change(self) -> str:
        old_str = "" if self.old_value is None else str(self.old_value)
        new_str = "" if self.new_value is None else str(self.new_value)
        return f"{self.field_name}: '{old_str}' -> '{new_str}'"


class RowDiff(BaseModel):
    primary_key: dict[str, str]
    status: DiffStatus
    field_diffs: list[FieldDiff] = Field(default_factory=list)
    old_data: dict[str, Any] = Field(default_factory=dict)
    new_data: dict[str, Any] = Field(default_factory=dict)

    @property
    def pk_display(self) -> str:
        return " | ".join(f"{k}: {v}" for k, v in self.primary_key.items())

    @property
    def changes_summary(self) -> str:
        if self.status == DiffStatus.ADDED:
            return "Item Added"
        if self.status == DiffStatus.REMOVED:
            return "Item Removed"
        if self.status == DiffStatus.UNCHANGED:
            return "No Changes"
        return "; ".join(f.format_change() for f in self.field_diffs)


class SheetSummary(BaseModel):
    total_old: int = 0
    total_new: int = 0
    added: int = 0
    removed: int = 0
    modified: int = 0
    unchanged: int = 0

    @property
    def total_changes(self) -> int:
        return self.added + self.removed + self.modified


class SheetDiff(BaseModel):
    sheet_name: str
    primary_key_cols: list[str]
    all_columns: list[str]
    columns_only_in_old: list[str] = Field(default_factory=list)
    columns_only_in_new: list[str] = Field(default_factory=list)
    row_diffs: list[RowDiff]
    summary: SheetSummary


class MenuDiffResult(BaseModel):
    file1_name: str
    file2_name: str
    exclude_kwickpos_id: bool = True
    sheets: dict[str, SheetDiff] = Field(default_factory=dict)

    @property
    def total_changes(self) -> int:
        return sum(s.summary.total_changes for s in self.sheets.values())
