"""Command-line interface (CLI) for comparing KwickPOS menu export spreadsheets.

================================================================================
CLI ARCHITECTURE & PIPELINE OVERVIEW:
--------------------------------------------------------------------------------
This script provides an automated, headless interface for running POS menu
comparisons from terminal scripts, batch jobs, or CI/CD automated pipelines.

Pipeline Stages:
1. Argument Parsing (argparse):
   - Accepts two positional Excel file paths (baseline vs. updated).
   - Configures output report destination (`-o` / `--output`).
   - Manages ID exclusion toggle via a mutually exclusive group
     (`--exclude-id` vs. `--include-id`).
   - Supports comparison mode selection (`common_columns` vs. `all_columns`).

2. File Validation:
   - Verifies both input files exist before attempting expensive Excel parsing.
   - Outputs descriptive error messages to standard error (`sys.stderr`) and
     returns non-zero exit codes on failure for proper shell script handling.

3. Ingestion & Normalization:
   - Uses `KwickPOSParser` to load sheets into pandas DataFrames.
   - Cleans blank rows/columns and filters internal ID columns if requested.

4. Comparison Engine:
   - Executes `MenuComparator.compare_menus()` using O(N) hash indexing.
   - Produces structured `MenuDiffResult` with complete row-level delta tracking.

5. CLI Summary Reporting:
   - Formats a human-readable ASCII summary table directly to the console.

6. Excel Report Generation:
   - Invokes `ExcelDiffReporter` to output a color-coded `.xlsx` audit report.
================================================================================
"""

import argparse
import sys
from pathlib import Path

# Ensure `src/` is on sys.path when invoked directly (`python src/diff_pos_menus/cli.py`)
_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)

from diff_pos_menus.engine.comparator import MenuComparator
from diff_pos_menus.parsers.kwickpos_parser import KwickPOSParser
from diff_pos_menus.reporters.excel_reporter import ExcelDiffReporter


def main() -> int:
    """
    Main entry point for the command-line application.

    Returns:
        0 on successful comparison and report export; 1 on error.
    """
    # -------------------------------------------------------------------------
    # 1. Define Command-Line Arguments
    # -------------------------------------------------------------------------
    parser = argparse.ArgumentParser(
        description="Diff POS Menus: Compare two KwickPOS menu export spreadsheets and identify differences.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Positional required arguments: the two menu files to compare
    parser.add_argument(
        "file1",
        help="Path to the original/baseline menu Excel export (e.g., Diff1.xlsx)",
    )
    parser.add_argument(
        "file2",
        help="Path to the updated/new menu Excel export (e.g., Diff2.xlsx)",
    )

    # Optional output file path
    parser.add_argument(
        "-o",
        "--output",
        default="menu_diff_report.xlsx",
        help="Path where the color-coded Excel audit report will be saved",
    )

    # Mutually exclusive flags for KwickPOS-ID column handling
    # By default, exclude_kwickpos_id is True to prevent internal database IDs from masking genuine item matches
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

    # Comparison mode selector
    parser.add_argument(
        "--compare-mode",
        choices=["common_columns", "all_columns"],
        default="common_columns",
        help=(
            "Comparison mode: 'common_columns' compares fields present in both files; "
            "'all_columns' treats absent columns as changed."
        ),
    )

    args = parser.parse_args()

    # -------------------------------------------------------------------------
    # 2. Validate Input Files
    # -------------------------------------------------------------------------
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

    # -------------------------------------------------------------------------
    # 3. Parse and Ingest Workbooks
    # -------------------------------------------------------------------------
    pos_parser = KwickPOSParser(exclude_kwickpos_id=args.exclude_kwickpos_id)

    try:
        menu1 = pos_parser.load_workbook(f1_path)
        menu2 = pos_parser.load_workbook(f2_path)
    except Exception as e:  # noqa: BLE001
        print(f"Failed to load Excel files: {e}", file=sys.stderr)
        return 1

    # -------------------------------------------------------------------------
    # 4. Execute Comparison Engine
    # -------------------------------------------------------------------------
    comparator = MenuComparator(parser=pos_parser)
    diff_result = comparator.compare_menus(
        menu1=menu1,
        menu2=menu2,
        file1_name=f1_path.name,
        file2_name=f2_path.name,
        exclude_kwickpos_id=args.exclude_kwickpos_id,
        compare_mode=args.compare_mode,
    )

    # -------------------------------------------------------------------------
    # 5. Print Summary Dashboard to Terminal
    # -------------------------------------------------------------------------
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

    # -------------------------------------------------------------------------
    # 6. Generate and Export Color-Coded Excel Audit Report
    # -------------------------------------------------------------------------
    reporter = ExcelDiffReporter()
    output_path = Path(args.output)
    print(f"\nGenerating styled Excel audit report at: {output_path.resolve()} ...")
    reporter.generate_report(diff_result, output_path)
    print("Report generated successfully!")

    return 0


if __name__ == "__main__":
    sys.exit(main())
