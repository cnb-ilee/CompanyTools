"""Unit tests for KwickPOS parser."""
import pandas as pd
from pathlib import Path
from src.parsers.kwickpos_parser import KwickPOSParser


def test_parser_exclude_kwickpos_id():
    diff1_path = Path("Diff1.xlsx")
    if not diff1_path.exists():
        return

    parser_excluded = KwickPOSParser(exclude_kwickpos_id=True)
    m1_excluded = parser_excluded.load_workbook(diff1_path)
    for sheet_name, df in m1_excluded.items():
        assert "KwickPOS-ID" not in df.columns

    parser_included = KwickPOSParser(exclude_kwickpos_id=False)
    m1_included = parser_included.load_workbook(diff1_path)
    # KwickPOS-ID should be present in Category and Items
    assert "KwickPOS-ID" in m1_included["Category"].columns
    assert "KwickPOS-ID" in m1_included["Items"].columns


def test_primary_key_resolution():
    parser = KwickPOSParser()
    assert parser.get_primary_key("Category", ["KwickPOS-ID", "Category Name", "Menu Name"]) == ["Category Name"]
    assert parser.get_primary_key("Items", ["Category Name", "Item Name", "Price"]) == ["Category Name", "Item Name"]
    assert parser.get_primary_key("Global Modifiers", ["Group Name", "Modifier Name", "Price"]) == ["Group Name", "Modifier Name"]
