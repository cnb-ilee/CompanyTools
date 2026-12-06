"""Parser and normalizer for KwickPOS Excel export workbooks.

This module is responsible for loading `.xlsx` / `.xls` spreadsheets exported from
KwickPOS, sanitizing messy or inconsistent table formatting, dropping blank filler
rows, optionally stripping internal database IDs, and extracting clean, typed
DataFrames indexed by composite business keys.
"""

from pathlib import Path
from typing import BinaryIO, ClassVar

import pandas as pd

from diff_pos_menus.utils.normalizer import normalize_str


class KwickPOSParser:
    """Handles loading, cleaning, and normalizing KwickPOS menu export spreadsheets.

    KwickPOS exports menus as multi-sheet workbooks. Typical sheets include:
      - 'Category': Departments / menu sections (e.g. Appetizers, Entrees, Drinks).
      - 'Items': Individual menu items, base prices, tax flags, kitchen printer assignments.
      - 'Global Modifiers': Option groups (e.g. Meat choices, spice levels, add-ons).
      - 'Special Requests': Kitchen prep instructions and optional upcharges.
      - 'Instructions': Informational help text intended for human operators (ignored).
    """

    # Non-data sheets that should be ignored during menu comparison
    DEFAULT_IGNORE_SHEETS: ClassVar[set[str]] = {"Instructions"}

    # Canonical primary key definitions mapped by lowercased sheet name.
    # POS items are uniquely defined by their Category + Item Name combination
    # (e.g., "Sushi Roll" -> "Spicy Tuna", vs "Appetizer" -> "Spicy Tuna").
    DEFAULT_PRIMARY_KEYS: ClassVar[dict[str, list[str]]] = {
        "category": ["Category Name"],
        "items": ["Category Name", "Item Name"],
        "global modifiers": ["Group Name", "Modifier Name"],
        "special requests": ["Group Name", "Name"],
    }

    def __init__(self, exclude_kwickpos_id: bool = True):
        """Initialize the parser.

        Args:
            exclude_kwickpos_id: If True, strips the internal database identifier
                column ('KwickPOS-ID') from all sheets to prevent false positive
                row differences between menu export versions.
        """
        self.exclude_kwickpos_id = exclude_kwickpos_id

    def load_workbook(
        self,
        file_source: str | Path | BinaryIO,
        exclude_kwickpos_id: bool | None = None,
    ) -> dict[str, pd.DataFrame]:
        """Load an Excel workbook, parse data sheets, and return a dictionary of cleaned DataFrames.

        Args:
            file_source: Either a local filesystem path (str or Path) or an in-memory
                binary byte stream (BinaryIO / BytesIO, such as from Streamlit).
            exclude_kwickpos_id: Optional override for the instance-level exclusion flag.

        Returns:
            Dictionary mapping sanitized sheet names to their cleaned pandas DataFrames.
        """
        if exclude_kwickpos_id is None:
            exclude_kwickpos_id = self.exclude_kwickpos_id

        # Open the Excel workbook using the openpyxl engine
        excel_file = pd.ExcelFile(file_source, engine="openpyxl")
        parsed_sheets: dict[str, pd.DataFrame] = {}

        for sheet_name in excel_file.sheet_names:
            clean_name = sheet_name.strip()

            # Skip metadata or instruction sheets
            if clean_name in self.DEFAULT_IGNORE_SHEETS:
                continue

            # Read raw sheet data:
            # - dtype=object: Prevents pandas from auto-converting SKU codes, phone numbers,
            #   or item codes with leading zeros into integers or floats prematurely.
            df = pd.read_excel(excel_file, sheet_name=sheet_name, dtype=object)

            # Clean column headers: Strip leading and trailing whitespace
            # (e.g. " Price " -> "Price")
            df.columns = [str(col).strip() for col in df.columns]

            # Step 1: Drop completely blank rows
            df = df.dropna(how="all")

            # Step 2: Drop Excel artifact columns:
            # When Excel tables have empty cells with formatting to the right, pandas
            # names them "Unnamed: 12", "Unnamed: 13", etc. If they contain no data,
            # we safely discard them while keeping columns that have genuine header names.
            unnamed_blank_cols = [
                c
                for c in df.columns
                if str(c).startswith("Unnamed:") and df[c].isna().all()
            ]
            if unnamed_blank_cols:
                df = df.drop(columns=unnamed_blank_cols)

            if df.empty:
                continue

            # Step 3: Exclude KwickPOS-ID column if requested
            # KwickPOS-ID is an internal database primary key. When comparing two menus,
            # if one file has IDs generated and the other does not (or has different IDs),
            # keeping this column would mark 100% of rows as "MODIFIED".
            if exclude_kwickpos_id:
                cols_to_drop = [
                    c
                    for c in df.columns
                    if c.lower().replace(" ", "").replace("_", "").replace("-", "")
                    == "kwickposid"
                ]
                if cols_to_drop:
                    df = df.drop(columns=cols_to_drop)

            # Step 4: Normalize all string cells by trimming whitespace and
            # converting float integers (e.g. 1.0 -> '1')
            for col in df.columns:
                df[col] = df[col].apply(
                    lambda x: normalize_str(x) if pd.notna(x) else None
                )

            # Step 5: Re-drop rows that might now be completely blank after whitespace trimming
            non_empty_mask = df.apply(
                lambda row: any(normalize_str(val) != "" for val in row), axis=1
            )
            df = df[non_empty_mask].reset_index(drop=True)

            if not df.empty:
                parsed_sheets[clean_name] = df

        return parsed_sheets

    def get_primary_key(self, sheet_name: str, columns: list[str]) -> list[str]:
        """Determine the business primary key columns for a given sheet.

        Resolves hierarchical composite keys using canonical POS rules:
        - 'Category': 'Category Name'
        - 'Items': 'Category Name' + 'Item Name'
        - 'Global Modifiers': 'Group Name' + 'Modifier Name'

        Falls back intelligently if certain column headers are missing or renamed.
        """
        # Create case-insensitive lookup table for column names
        col_lookup = {c.lower(): c for c in columns}
        sheet_key = sheet_name.strip().lower()

        # Check canonical predefined keys
        if sheet_key in self.DEFAULT_PRIMARY_KEYS:
            desired_keys = self.DEFAULT_PRIMARY_KEYS[sheet_key]
            # Match case-insensitively
            matched_keys = [
                col_lookup[k.lower()] for k in desired_keys if k.lower() in col_lookup
            ]
            if len(matched_keys) == len(desired_keys):
                return matched_keys

            # Partial fallback for Items sheet if Category Name is not found
            if sheet_key == "items" and "item name" in col_lookup:
                return [col_lookup["item name"]]

        # General heuristic: If sheet has both 'Category Name' and 'Item Name', use both
        if "item name" in col_lookup:
            if "category name" in col_lookup:
                return [col_lookup["category name"], col_lookup["item name"]]
            return [col_lookup["item name"]]

        if "category name" in col_lookup:
            return [col_lookup["category name"]]

        # Default fallback: First available column
        return [columns[0]] if columns else []
