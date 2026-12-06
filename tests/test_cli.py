"""Unit tests for the CLI entrypoint."""

import sys
from pathlib import Path

import pandas as pd

from diff_pos_menus.cli import main


def test_cli_missing_input_file_returns_nonzero(tmp_path, monkeypatch):
    """CLI returns exit code 1 when an input file does not exist."""
    missing1 = tmp_path / "missing1.xlsx"
    missing2 = tmp_path / "missing2.xlsx"
    monkeypatch.setattr(sys, "argv", ["diff-pos-menus", str(missing1), str(missing2)])
    assert main() == 1


def test_cli_generates_report_from_synthetic_workbooks(tmp_path, monkeypatch):
    """CLI compares two synthetic Excel workbooks and writes an output report."""
    f1 = tmp_path / "menu1.xlsx"
    f2 = tmp_path / "menu2.xlsx"
    out = tmp_path / "report.xlsx"

    with pd.ExcelWriter(f1, engine="openpyxl") as writer:
        pd.DataFrame(
            [{"Category Name": "Sushi", "Item Name": "Tuna Roll", "Price": 6.0}]
        ).to_excel(writer, sheet_name="Items", index=False)

    with pd.ExcelWriter(f2, engine="openpyxl") as writer:
        pd.DataFrame(
            [
                {"Category Name": "Sushi", "Item Name": "Tuna Roll", "Price": 6.5},
                {"Category Name": "Sushi", "Item Name": "Salmon Roll", "Price": 7.0},
            ]
        ).to_excel(writer, sheet_name="Items", index=False)

    monkeypatch.setattr(
        sys,
        "argv",
        ["diff-pos-menus", str(f1), str(f2), "-o", str(out)],
    )
    assert main() == 0
    assert Path(out).exists()
    assert Path(out).stat().st_size > 0
