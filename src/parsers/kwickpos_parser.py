"""Parser and normalizer for KwickPOS Excel export workbooks."""

from pathlib import Path
from typing import BinaryIO

import pandas as pd

from src.utils.normalizer import normalize_str


class KwickPOSParser:
    """Handles loading and normalizing KwickPOS menu export spreadsheets."""

    DEFAULT_IGNORE_SHEETS = {"Instructions"}

    # Canonical primary key definitions by sheet name (lowercased lookup)
    DEFAULT_PRIMARY_KEYS: dict[str, list[str]] = {
        "category": ["Category Name"],
        "items": ["Category Name", "Item Name"],
        "global modifiers": ["Group Name", "Modifier Name"],
        "special requests": ["Group Name", "Name"],
    }

    def __init__(self, exclude_kwickpos_id: bool = True):
        self.exclude_kwickpos_id = exclude_kwickpos_id

    def load_workbook(
        self,
        file_source: str | Path | BinaryIO,
        exclude_kwickpos_id: bool | None = None,
    ) -> dict[str, pd.DataFrame]:
        """
        Load an Excel workbook, parse data sheets, and return a dictionary of cleaned DataFrames.
        """
        if exclude_kwickpos_id is None:
            exclude_kwickpos_id = self.exclude_kwickpos_id

        excel_file = pd.ExcelFile(file_source, engine="openpyxl")
        parsed_sheets: dict[str, pd.DataFrame] = {}

        for sheet_name in excel_file.sheet_names:
            clean_name = sheet_name.strip()
            if clean_name in self.DEFAULT_IGNORE_SHEETS:
                continue

            df = pd.read_excel(excel_file, sheet_name=sheet_name, dtype=object)

            # Strip whitespace from headers
            df.columns = [str(col).strip() for col in df.columns]

            # Drop completely blank rows
            df = df.dropna(how="all")

            # Drop Unnamed trailing columns that are completely blank
            unnamed_blank_cols = [
                c
                for c in df.columns
                if str(c).startswith("Unnamed:") and df[c].isna().all()
            ]
            if unnamed_blank_cols:
                df = df.drop(columns=unnamed_blank_cols)

            if df.empty:
                continue

            # Exclude KwickPOS-ID column if requested
            if exclude_kwickpos_id:
                cols_to_drop = [
                    c
                    for c in df.columns
                    if c.lower().replace(" ", "").replace("_", "").replace("-", "")
                    == "kwickposid"
                ]
                if cols_to_drop:
                    df = df.drop(columns=cols_to_drop)

            # Strip whitespace in string columns
            for col in df.columns:
                df[col] = df[col].apply(
                    lambda x: normalize_str(x) if pd.notna(x) else None
                )

            # Re-drop completely blank rows if any were made empty by stripping
            non_empty_mask = df.apply(
                lambda row: any(normalize_str(val) != "" for val in row), axis=1
            )
            df = df[non_empty_mask].reset_index(drop=True)

            if not df.empty:
                parsed_sheets[clean_name] = df

        return parsed_sheets

    def get_primary_key(self, sheet_name: str, columns: list[str]) -> list[str]:
        """
        Determine the primary key columns for a given sheet based on known KwickPOS schemas
        or column heuristics.
        """
        col_lookup = {c.lower(): c for c in columns}
        sheet_key = sheet_name.strip().lower()

        if sheet_key in self.DEFAULT_PRIMARY_KEYS:
            desired_keys = self.DEFAULT_PRIMARY_KEYS[sheet_key]
            # Check if all desired keys exist in columns (case-insensitive)
            matched_keys = [
                col_lookup[k.lower()] for k in desired_keys if k.lower() in col_lookup
            ]
            if len(matched_keys) == len(desired_keys):
                return matched_keys
            # Partial fallback if 'Category Name' is missing from Items
            if sheet_key == "items" and "item name" in col_lookup:
                return [col_lookup["item name"]]

        # Fallback: check if 'Item Name' or 'Category Name' exists
        if "item name" in col_lookup:
            if "category name" in col_lookup:
                return [col_lookup["category name"], col_lookup["item name"]]
            return [col_lookup["item name"]]

        if "category name" in col_lookup:
            return [col_lookup["category name"]]

        # Default fallback: First column
        return [columns[0]] if columns else []
