"""Core comparison engine for POS menus."""

from typing import Any

import pandas as pd

from src.parsers.kwickpos_parser import KwickPOSParser
from src.utils.normalizer import normalize_str, values_are_equal

from .models import (
    DiffStatus,
    FieldDiff,
    MenuDiffResult,
    RowDiff,
    SheetDiff,
    SheetSummary,
)


class MenuComparator:
    """Compares two parsed POS menu representations and identifies all additions, removals, and field changes."""

    def __init__(self, parser: KwickPOSParser | None = None):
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
        Compare two DataFrames for the same sheet and generate structured row-level diffs.
        compare_mode: "common_columns" (compares columns present in both files) or "all_columns".
        """
        # Determine unified list of columns in clean order
        all_cols: list[str] = []
        for col in list(df1.columns) + list(df2.columns):
            if col not in all_cols:
                all_cols.append(col)

        cols_only_in_old = [c for c in df1.columns if c not in df2.columns]
        cols_only_in_new = [c for c in df2.columns if c not in df1.columns]

        # Determine primary key
        if custom_pks:
            pk_cols = [c for c in custom_pks if c in all_cols]
        else:
            pk_cols = self.parser.get_primary_key(sheet_name, all_cols)

        if not pk_cols:
            # Fallback to all columns if no distinct primary key
            pk_cols = all_cols[:1] if all_cols else ["ID"]

        # Columns to compare for field changes
        if compare_mode == "common_columns":
            cols_to_compare = [
                c
                for c in all_cols
                if c in df1.columns and c in df2.columns and c not in pk_cols
            ]
        else:
            cols_to_compare = [c for c in all_cols if c not in pk_cols]

        # Helper to extract a normalized string PK from a row dict
        def make_pk_tuple(row: dict[str, Any]) -> tuple[str, ...]:
            return tuple(normalize_str(row.get(col, "")) for col in pk_cols)

        # Index rows from df1 and df2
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

        # Check removed & modified / unchanged
        for pk, r1 in map1.items():
            pk_dict = {col: normalize_str(r1.get(col, "")) for col in pk_cols}

            if pk not in map2:
                # Removed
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
                # Present in both -> Check field differences
                r2 = map2[pk]
                field_diffs: list[FieldDiff] = []

                # Check columns to compare
                for col in cols_to_compare:
                    v1 = r1.get(col)
                    v2 = r2.get(col)
                    if not values_are_equal(v1, v2):
                        field_diffs.append(
                            FieldDiff(
                                field_name=col,
                                old_value=v1,
                                new_value=v2,
                            )
                        )

                if field_diffs:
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
                    row_diffs.append(
                        RowDiff(
                            primary_key=pk_dict,
                            status=DiffStatus.UNCHANGED,
                            old_data=r1,
                            new_data=r2,
                        )
                    )
                    unchanged_count += 1

        # Check added (in map2 but not in map1)
        for pk, r2 in map2.items():
            if pk not in map1:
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

        # Sort row_diffs: MODIFIED first, then ADDED, then REMOVED, then UNCHANGED, then alphabetically by PK
        status_priority = {
            DiffStatus.MODIFIED: 0,
            DiffStatus.ADDED: 1,
            DiffStatus.REMOVED: 2,
            DiffStatus.UNCHANGED: 3,
        }
        row_diffs.sort(key=lambda x: (status_priority[x.status], x.pk_display))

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
        Run a full comparison across all sheets in both menus.
        """
        all_sheet_names: list[str] = []
        for name in list(menu1.keys()) + list(menu2.keys()):
            if name not in all_sheet_names:
                all_sheet_names.append(name)

        sheet_diffs: dict[str, SheetDiff] = {}
        for s_name in all_sheet_names:
            df1 = menu1.get(s_name, pd.DataFrame())
            df2 = menu2.get(s_name, pd.DataFrame())

            # Skip if both are empty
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
