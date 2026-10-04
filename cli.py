"""Command-line interface for comparing KwickPOS menu export files."""

import argparse
import sys
from pathlib import Path

from src.engine.comparator import MenuComparator
from src.parsers.kwickpos_parser import KwickPOSParser
from src.reporters.excel_reporter import ExcelDiffReporter


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Diff POS Menus: Compare two KwickPOS menu export spreadsheets and identify differences.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument(
        "file1",
        help="Path to the original/baseline menu Excel export (e.g., Diff1.xlsx)",
    )
    parser.add_argument(
        "file2",
        help="Path to the updated/new menu Excel export (e.g., Diff2.xlsx)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="menu_diff_report.xlsx",
        help="Path where the color-coded Excel audit report will be saved",
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--exclude-id",
        dest="exclude_kwickpos_id",
        action="store_true",
        default=True,
        help="Exclude 'KwickPOS-ID' column from comparison (recommended)",
    )
    group.add_argument(
        "--include-id",
        dest="exclude_kwickpos_id",
        action="store_false",
        help="Include 'KwickPOS-ID' column in comparison",
    )

    parser.add_argument(
        "--compare-mode",
        choices=["common_columns", "all_columns"],
        default="common_columns",
        help="Comparison mode: 'common_columns' compares fields present in both files; 'all_columns' treats absent columns as changed.",
    )

    args = parser.parse_args()

    f1_path = Path(args.file1)
    f2_path = Path(args.file2)

    if not f1_path.exists():
        print(f"Error: Original file not found at '{f1_path}'", file=sys.stderr)
        return 1

    if not f2_path.exists():
        print(f"Error: Updated file not found at '{f2_path}'", file=sys.stderr)
        return 1

    print(f"Loading '{f1_path.name}' and '{f2_path.name}'...")
    print(f"Exclude KwickPOS-ID: {args.exclude_kwickpos_id}")
    print(f"Comparison Mode: {args.compare_mode}")

    pos_parser = KwickPOSParser(exclude_kwickpos_id=args.exclude_kwickpos_id)

    try:
        menu1 = pos_parser.load_workbook(f1_path)
        menu2 = pos_parser.load_workbook(f2_path)
    except Exception as e:
        print(f"Failed to load Excel files: {e}", file=sys.stderr)
        return 1

    comparator = MenuComparator(parser=pos_parser)
    diff_result = comparator.compare_menus(
        menu1=menu1,
        menu2=menu2,
        file1_name=f1_path.name,
        file2_name=f2_path.name,
        exclude_kwickpos_id=args.exclude_kwickpos_id,
        compare_mode=args.compare_mode,
    )

    print("\n" + "=" * 65)
    print("           KWICKPOS MENU COMPARISON SUMMARY")
    print("=" * 65)
    print(
        f"{'Sheet Name':<20} | {'Added':<6} | {'Removed':<7} | {'Modified':<8} | {'Unchanged':<9}"
    )
    print("-" * 65)

    for sheet_name, sheet_diff in diff_result.sheets.items():
        s = sheet_diff.summary
        print(
            f"{sheet_name:<20} | {s.added:<6} | {s.removed:<7} | {s.modified:<8} | {s.unchanged:<9}"
        )

    print("-" * 65)
    print(f"Total Changes Detected: {diff_result.total_changes}")
    print("=" * 65)

    reporter = ExcelDiffReporter()
    output_path = Path(args.output)
    print(f"\nGenerating styled Excel audit report at: {output_path.resolve()} ...")
    reporter.generate_report(diff_result, output_path)
    print("Report generated successfully!")

    return 0


if __name__ == "__main__":
    sys.exit(main())
