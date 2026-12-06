"""Core comparison engine for POS menus.

================================================================================
ALGORITHMIC ARCHITECTURE & COMPARISON STRATEGY:
--------------------------------------------------------------------------------
Comparing large tabular datasets across two spreadsheet versions efficiently
requires careful index design and schema handling:

1. High-Performance Indexing: O(N + M) vs O(N * M):
   A naive nested loop (checking each row in File 1 against every row in File 2)
   runs in O(N * M) quadratic time. For a menu with 5,000 items, that would take
   25 million iterations!
   Instead, we build hash maps (dictionaries) indexed by a composite primary key tuple:
     `pk_tuple = tuple(normalize_str(row[col]) for col in pk_cols)`
   Constructing the hash map takes O(N + M) linear time, and row lookups are O(1)
   constant time.

2. Schema Drift & Comparison Modes:
   POS exports often have schema discrepancies between versions (for example, File 2
   might introduce new optional columns like "Vendor Name" or "Cost").
   - `compare_mode="common_columns"` (Default & Recommended):
     Compares only columns that exist in BOTH files. If a new column was added to
     the spreadsheet, we don't falsely flag every single row as "MODIFIED".
     Instead, the new columns are noted in the summary metadata.
   - `compare_mode="all_columns"`:
     Compares all columns from both files. If a column is missing in File 1,
     its value is treated as empty/None.

3. Deterministic Delta Categorization:
   - ADDED: Primary key exists in File 2 but not in File 1.
   - REMOVED: Primary key exists in File 1 but not in File 2.
   - MODIFIED: Primary key exists in both files, but at least one compared field
     fails semantic equality (`values_are_equal == False`).
   - UNCHANGED: Primary key exists in both files and all compared fields match.

4. Intuitive Delta Sorting:
   Rows are sorted deterministically with the most important changes first:
   MODIFIED (0) ➔ ADDED (1) ➔ REMOVED (2) ➔ UNCHANGED (3),
   and alphabetically by primary key within each group.
================================================================================
"""

from typing import Any

import pandas as pd

from diff_pos_menus.parsers.kwickpos_parser import KwickPOSParser
from diff_pos_menus.utils.normalizer import normalize_str, values_are_equal

from .models import (
    DiffStatus,
    FieldDiff,
    MenuDiffResult,
    RowDiff,
    SheetDiff,
    SheetSummary,
)


class MenuComparator:
    """
    Compares two parsed POS menu representations and identifies all additions,
    removals, and field-level modifications.
    """

    def __init__(self, parser: KwickPOSParser | None = None):
        """
        Initialize the comparator.

        Args:
            parser: KwickPOSParser instance used to resolve domain primary keys.
                    If omitted, a default parser instance is initialized.
        """
        self.parser = parser or KwickPOSParser()

    def compare_sheet(
        self,
        sheet_name: str,
        df1: pd.DataFrame,
        df2: pd.DataFrame,
        custom_pks: list[str] | None = None,
        compare_mode: str = "common_columns",
    ) -> SheetDiff:
        """
        Compare two DataFrames representing the same sheet across two file versions.

        Algorithm Steps:
        1. Unified Schema Detection: Computes unified column order and tracks dropped/added columns.
        2. Primary Key Resolution: Uses domain rules (e.g. ['Item Name', 'Category']) to match rows.
        3. Fast Hash Mapping: Indexes both DataFrames into memory by composite primary key.
        4. Pass 1 (File 1 Baseline): Finds REMOVED rows (missing in File 2) and MODIFIED/UNCHANGED rows.
        5. Pass 2 (File 2 Updated): Finds ADDED rows (missing in File 1).
        6. Sorting & Aggregation: Sorts records by status urgency and tallies statistics.

        Args:
            sheet_name: The name of the sheet being compared (e.g. 'Items').
            df1: Baseline DataFrame from original menu.
            df2: Updated DataFrame from new menu.
            custom_pks: Optional explicit list of columns to treat as the unique key.
            compare_mode: 'common_columns' (default) or 'all_columns'.

        Returns:
            SheetDiff containing all row-level deltas and statistical summary.
        """
        # ---------------------------------------------------------------------
        # 1. Unified Column Ordering & Schema Drift Detection
        # ---------------------------------------------------------------------
        # Preserve original column ordering from df1, appending any newly introduced columns from df2
        all_cols: list[str] = []
        for col in list(df1.columns) + list(df2.columns):
            if col not in all_cols:
                all_cols.append(col)

        # Detect columns present in one version but dropped or added in the other
        cols_only_in_old = [c for c in df1.columns if c not in df2.columns]
        cols_only_in_new = [c for c in df2.columns if c not in df1.columns]

        # ---------------------------------------------------------------------
        # 2. Determine Primary Key Columns
        # ---------------------------------------------------------------------
        # Rows are paired between versions using this primary key
        if custom_pks:
            pk_cols = [c for c in custom_pks if c in all_cols]
        else:
            pk_cols = self.parser.get_primary_key(sheet_name, all_cols)

        # Fallback safeguard: If no domain primary key matches, use the first column
        if not pk_cols:
            pk_cols = all_cols[:1] if all_cols else ["ID"]

        # ---------------------------------------------------------------------
        # 3. Determine Columns to Compare for Value Changes
        # ---------------------------------------------------------------------
        # Exclude primary key columns from field diff checks (since PK is identity)
        if compare_mode == "common_columns":
            cols_to_compare = [
                c
                for c in all_cols
                if c in df1.columns and c in df2.columns and c not in pk_cols
            ]
        else:
            cols_to_compare = [c for c in all_cols if c not in pk_cols]

        # Helper function: extracts normalized string values of the primary key columns as a hashable tuple
        def make_pk_tuple(row: dict[str, Any]) -> tuple[str, ...]:
            return tuple(normalize_str(row.get(col, "")) for col in pk_cols)

        # ---------------------------------------------------------------------
        # 4. Hash Indexing: O(N) setup for O(1) lookups
        # ---------------------------------------------------------------------
        records1 = df1.to_dict(orient="records") if not df1.empty else []
        records2 = df2.to_dict(orient="records") if not df2.empty else []

        map1: dict[tuple[str, ...], dict[str, Any]] = {}
        for r in records1:
            pk = make_pk_tuple(r)
            map1[pk] = r

        map2: dict[tuple[str, ...], dict[str, Any]] = {}
        for r in records2:
            pk = make_pk_tuple(r)
            map2[pk] = r

        row_diffs: list[RowDiff] = []
        added_count = 0
        removed_count = 0
        modified_count = 0
        unchanged_count = 0

        # ---------------------------------------------------------------------
        # 5. Pass 1: Scan File 1 records against File 2
        # ---------------------------------------------------------------------
        for pk, r1 in map1.items():
            # Build human-readable dictionary of PK fields for display
            pk_dict = {col: normalize_str(r1.get(col, "")) for col in pk_cols}

            if pk not in map2:
                # Row exists in File 1 but disappeared in File 2 -> REMOVED
                row_diffs.append(
                    RowDiff(
                        primary_key=pk_dict,
                        status=DiffStatus.REMOVED,
                        old_data=r1,
                        new_data={},
                    )
                )
                removed_count += 1
            else:
                # Row exists in both versions -> Compare individual field values
                r2 = map2[pk]
                field_diffs: list[FieldDiff] = []

                for col in cols_to_compare:
                    v1 = r1.get(col)
                    v2 = r2.get(col)
                    # Check semantic equality using normalizer rules
                    if not values_are_equal(v1, v2):
                        field_diffs.append(
                            FieldDiff(
                                field_name=col,
                                old_value=v1,
                                new_value=v2,
                            )
                        )

                if field_diffs:
                    # One or more fields differed -> MODIFIED
                    row_diffs.append(
                        RowDiff(
                            primary_key=pk_dict,
                            status=DiffStatus.MODIFIED,
                            field_diffs=field_diffs,
                            old_data=r1,
                            new_data=r2,
                        )
                    )
                    modified_count += 1
                else:
                    # All compared fields match identically -> UNCHANGED
                    row_diffs.append(
                        RowDiff(
                            primary_key=pk_dict,
                            status=DiffStatus.UNCHANGED,
                            old_data=r1,
                            new_data=r2,
                        )
                    )
                    unchanged_count += 1

        # ---------------------------------------------------------------------
        # 6. Pass 2: Find newly introduced records in File 2
        # ---------------------------------------------------------------------
        for pk, r2 in map2.items():
            if pk not in map1:
                # Row exists in File 2 but was not in File 1 -> ADDED
                pk_dict = {col: normalize_str(r2.get(col, "")) for col in pk_cols}
                row_diffs.append(
                    RowDiff(
                        primary_key=pk_dict,
                        status=DiffStatus.ADDED,
                        old_data={},
                        new_data=r2,
                    )
                )
                added_count += 1

        # ---------------------------------------------------------------------
        # 7. Sort Rows Intuitively
        # ---------------------------------------------------------------------
        # Prioritize action items: MODIFIED first, then ADDED, then REMOVED, then UNCHANGED.
        # Within each status group, sort alphabetically by primary key.
        status_priority = {
            DiffStatus.MODIFIED: 0,
            DiffStatus.ADDED: 1,
            DiffStatus.REMOVED: 2,
            DiffStatus.UNCHANGED: 3,
        }
        row_diffs.sort(key=lambda x: (status_priority[x.status], x.pk_display))

        # ---------------------------------------------------------------------
        # 8. Compute Sheet Statistics
        # ---------------------------------------------------------------------
        summary = SheetSummary(
            total_old=len(records1),
            total_new=len(records2),
            added=added_count,
            removed=removed_count,
            modified=modified_count,
            unchanged=unchanged_count,
        )

        return SheetDiff(
            sheet_name=sheet_name,
            primary_key_cols=pk_cols,
            all_columns=all_cols,
            columns_only_in_old=cols_only_in_old,
            columns_only_in_new=cols_only_in_new,
            row_diffs=row_diffs,
            summary=summary,
        )

    def compare_menus(
        self,
        menu1: dict[str, pd.DataFrame],
        menu2: dict[str, pd.DataFrame],
        file1_name: str = "File 1",
        file2_name: str = "File 2",
        exclude_kwickpos_id: bool = True,
        compare_mode: str = "common_columns",
    ) -> MenuDiffResult:
        """
        Run a complete comparison across all sheets in both menu workbooks.

        Args:
            menu1: Dictionary of sheet_name -> DataFrame for the baseline menu.
            menu2: Dictionary of sheet_name -> DataFrame for the updated menu.
            file1_name: Display label for File 1.
            file2_name: Display label for File 2.
            exclude_kwickpos_id: Flag recorded in metadata.
            compare_mode: 'common_columns' or 'all_columns'.

        Returns:
            MenuDiffResult containing full multi-sheet diff tree and global aggregates.
        """
        # Determine the union of all sheet names present in either workbook
        all_sheet_names: list[str] = []
        for name in list(menu1.keys()) + list(menu2.keys()):
            if name not in all_sheet_names:
                all_sheet_names.append(name)

        sheet_diffs: dict[str, SheetDiff] = {}
        for s_name in all_sheet_names:
            df1 = menu1.get(s_name, pd.DataFrame())
            df2 = menu2.get(s_name, pd.DataFrame())

            # Skip comparison if sheet is completely empty in both workbooks
            if df1.empty and df2.empty:
                continue

            diff = self.compare_sheet(s_name, df1, df2, compare_mode=compare_mode)
            sheet_diffs[s_name] = diff

        return MenuDiffResult(
            file1_name=file1_name,
            file2_name=file2_name,
            exclude_kwickpos_id=exclude_kwickpos_id,
            sheets=sheet_diffs,
        )
