"""
KwickPOS Menu Export Parser & Filename Utilities
================================================

Description:
    Reusable module for parsing KwickPOS menu export files (`.csv`, `.xlsx`, `.xlsm`)
    and extracting item metadata (`Category Name` and `Item Name`) keyed by `KwickPOS-ID`.

    Only the Items section/table (identified by the header row containing
    `KwickPOS-ID`, `Category Name`, and `Item Name`) is parsed so that Category IDs
    and Global Modifier IDs are never confused with Item IDs.

Requirements:
    - Python 3.8+ (built-in `csv` for `.csv` files)
    - `openpyxl` for `.xlsx` / `.xlsm` files
"""

import csv
import os
import re
from collections.abc import Iterable


def sanitize_filename(text: str) -> str:
    """Sanitize a string so it is safe to use in Windows/POSIX filenames."""
    # Replace slashes and pipes with hyphens so names like "Coffee/Tea" stay readable
    cleaned = text.strip().replace("/", "-").replace("\\", "-").replace("|", "-")
    # Remove other illegal filename characters and control chars
    cleaned = re.sub(r'[<>:"?*\x00-\x1f]', "", cleaned)
    # Collapse consecutive whitespace
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # Strip trailing dots/spaces (disallowed on Windows)
    cleaned = cleaned.rstrip(". ")
    return cleaned


def load_items_from_rows(rows: Iterable[list[object]]) -> dict[str, tuple[str, str]]:
    """
    Scan rows from a KwickPOS export and extract `{kwickpos_id: (category, item_name)}`
    strictly from the Items section (identified by `KwickPOS-ID`, `Category Name`, `Item Name`).
    """
    items: dict[str, tuple[str, str]] = {}
    in_items_section = False
    id_idx = cat_idx = item_idx = -1

    for row in rows:
        cells = [str(c).strip() if c is not None else "" for c in row]
        if not any(cells):
            continue

        # Detect the Items header row specifically (excludes Categories & Modifiers)
        if "KwickPOS-ID" in cells and "Category Name" in cells and "Item Name" in cells:
            in_items_section = True
            id_idx = cells.index("KwickPOS-ID")
            cat_idx = cells.index("Category Name")
            item_idx = cells.index("Item Name")
            continue

        # Stop when another KwickPOS-ID section header begins (e.g., Modifiers/Vendors)
        if in_items_section and "KwickPOS-ID" in cells:
            in_items_section = False
            continue

        if in_items_section:
            max_idx = max(id_idx, cat_idx, item_idx)
            if len(cells) <= max_idx:
                continue

            item_id = cells[id_idx]
            category = cells[cat_idx]
            item_name = cells[item_idx]

            # Handle Excel numeric cells like "15.0" if any
            if item_id.endswith(".0") and item_id[:-2].isdigit():
                item_id = item_id[:-2]

            if item_id.isdigit() and category and item_name:
                items[item_id] = (category, item_name)

    return items


def load_menu_items(menu_path: str) -> dict[str, tuple[str, str]]:
    """Load KwickPOS item mappings `{id: (category, item_name)}` from a .csv or .xlsx file."""
    if not os.path.isfile(menu_path):
        raise FileNotFoundError(f"Menu file not found: {menu_path}")

    ext = os.path.splitext(menu_path)[1].lower()

    if ext == ".csv":
        with open(menu_path, "r", encoding="utf-8-sig", newline="") as f:
            return load_items_from_rows(csv.reader(f))

    if ext in (".xlsx", ".xlsm"):
        try:
            import openpyxl
        except ImportError as exc:
            raise RuntimeError(
                "Reading .xlsx files requires openpyxl. Install it with: pip install openpyxl"
            ) from exc

        wb = openpyxl.load_workbook(menu_path, read_only=True, data_only=True)
        try:
            items: dict[str, tuple[str, str]] = {}
            for sheet in wb.worksheets:
                items.update(load_items_from_rows(sheet.iter_rows(values_only=True)))
            return items
        finally:
            wb.close()

    raise ValueError(f"Unsupported menu file format '{ext}'. Use .csv or .xlsx.")


def build_item_filename(
    item_id: str,
    customer_name: str,
    menu_items: dict[str, tuple[str, str]] | None = None,
    ext: str = ".jpg",
) -> str:
    """
    Build the target filename for an image ID:
    - If `menu_items` is provided and `item_id` is found: `<Category>_<ItemName><ext>`
    - Otherwise: `<customer_name>_<item_id><ext>`
    """
    if menu_items and item_id in menu_items:
        category, item_name = menu_items[item_id]
        safe_cat = sanitize_filename(category)
        safe_item = sanitize_filename(item_name)
        if safe_cat and safe_item:
            return f"{safe_cat}_{safe_item}{ext}"

    safe_customer = sanitize_filename(customer_name) or "store"
    return f"{safe_customer}_{item_id}{ext}"
