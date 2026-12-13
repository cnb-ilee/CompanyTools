"""Unit and integration tests for menu comparator engine."""

import io
from pathlib import Path

import openpyxl
import pandas as pd

from diff_pos_menus.engine.comparator import MenuComparator
from diff_pos_menus.engine.models import DiffStatus
from diff_pos_menus.parsers.kwickpos_parser import KwickPOSParser
from diff_pos_menus.reporters.excel_reporter import ExcelDiffReporter


def test_synthetic_sheet_diff():
    parser = KwickPOSParser()
    comparator = MenuComparator(parser=parser)

    df1 = pd.DataFrame([
        {"Category Name": "Appetizer", "Item Name": "Edamame", "Price": 5.0, "Taxable": "Yes"},
        {"Category Name": "Appetizer", "Item Name": "Gyoza", "Price": 6.0, "Taxable": "Yes"},
        {"Category Name": "Appetizer", "Item Name": "Spring Roll", "Price": 4.0, "Taxable": "Yes"},
    ])

    df2 = pd.DataFrame([
        # Modified Price (5.0 -> 5.5)
        {"Category Name": "Appetizer", "Item Name": "Edamame", "Price": 5.5, "Taxable": "Yes"},
        # Unchanged
        {"Category Name": "Appetizer", "Item Name": "Gyoza", "Price": 6.0, "Taxable": "Yes"},
        # Added
        {"Category Name": "Appetizer", "Item Name": "Shumai", "Price": 7.0, "Taxable": "Yes"},
        # Spring Roll was removed
    ])

    diff = comparator.compare_sheet("Items", df1, df2)

    assert diff.summary.added == 1
    assert diff.summary.removed == 1
    assert diff.summary.modified == 1
    assert diff.summary.unchanged == 1

    status_map = {r.pk_display: r.status for r in diff.row_diffs}
    assert status_map["Category Name: Appetizer | Item Name: Shumai"] == DiffStatus.ADDED
    assert status_map["Category Name: Appetizer | Item Name: Spring Roll"] == DiffStatus.REMOVED
    assert status_map["Category Name: Appetizer | Item Name: Edamame"] == DiffStatus.MODIFIED
    assert status_map["Category Name: Appetizer | Item Name: Gyoza"] == DiffStatus.UNCHANGED


def test_integration_diff1_and_diff2():
    f1 = Path("Diff1.xlsx")
    f2 = Path("Diff2.xlsx")
    if not f1.exists() or not f2.exists():
        return

    parser = KwickPOSParser(exclude_kwickpos_id=True)
    m1 = parser.load_workbook(f1)
    m2 = parser.load_workbook(f2)

    comparator = MenuComparator(parser=parser)
    result = comparator.compare_menus(m1, m2, "Diff1.xlsx", "Diff2.xlsx", exclude_kwickpos_id=True)

    # Categories: all 13 unchanged
    assert result.sheets["Category"].summary.unchanged == 13
    assert result.sheets["Category"].summary.added == 0
    assert result.sheets["Category"].summary.removed == 0
    assert result.sheets["Category"].summary.modified == 0

    # Items: 20 added, 29 removed, 45 modified, 87 unchanged
    items_summary = result.sheets["Items"].summary
    assert items_summary.added == 20
    assert items_summary.removed == 29
    assert items_summary.modified == 45
    assert items_summary.unchanged == 87

    # Global Modifiers: with KwickPOS-ID excluded, all 10 are identical
    mod_summary = result.sheets["Global Modifiers"].summary
    assert mod_summary.added == 0
    assert mod_summary.removed == 0
    assert mod_summary.modified == 0
    assert mod_summary.unchanged == 10

    # Verify report generation runs cleanly
    reporter = ExcelDiffReporter()
    output_test_file = Path("test_generated_report.xlsx")
    reporter.generate_report(result, output_test_file)
    assert output_test_file.exists()
    assert output_test_file.stat().st_size > 0
    output_test_file.unlink(missing_ok=True)


def test_compare_modes_and_in_memory_excel_report():
    """Verify common_columns vs all_columns schema-drift handling and BytesIO report generation."""
    comparator = MenuComparator()

    df1 = pd.DataFrame([{"Category Name": "Drinks", "Item Name": "Cola", "Price": 2.5}])
    df2 = pd.DataFrame(
        [{"Category Name": "Drinks", "Item Name": "Cola", "Price": "$2.50", "Cost": 0.5}]
    )

    common_result = comparator.compare_menus(
        {"Items": df1}, {"Items": df2}, compare_mode="common_columns"
    )
    assert common_result.total_changes == 0
    assert common_result.sheets["Items"].columns_only_in_new == ["Cost"]

    all_cols_result = comparator.compare_menus(
        {"Items": df1}, {"Items": df2}, compare_mode="all_columns"
    )
    assert all_cols_result.total_changes == 1
    assert all_cols_result.sheets["Items"].row_diffs[0].status == DiffStatus.MODIFIED

    buf = io.BytesIO()
    ExcelDiffReporter().generate_report(all_cols_result, buf)
    buf.seek(0)
    wb = openpyxl.load_workbook(buf)
    assert "Summary Dashboard" in wb.sheetnames
    assert "Items Diff" in wb.sheetnames
