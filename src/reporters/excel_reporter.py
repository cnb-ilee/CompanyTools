"""Excel export reporter formatting POS menu comparison deltas with openpyxl."""

from datetime import datetime
from pathlib import Path
from typing import BinaryIO

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.engine.models import DiffStatus, MenuDiffResult, SheetDiff


class ExcelDiffReporter:
    """Generates styled Excel workbooks containing color-coded menu differences and summary dashboards."""

    # Color Fills
    FILL_ADDED = PatternFill(
        start_color="E2EFDA", end_color="E2EFDA", fill_type="solid"
    )  # Light Soft Green
    FILL_REMOVED = PatternFill(
        start_color="FCE4D6", end_color="FCE4D6", fill_type="solid"
    )  # Light Soft Red
    FILL_MODIFIED = PatternFill(
        start_color="FFF2CC", end_color="FFF2CC", fill_type="solid"
    )  # Soft Yellow
    FILL_CELL_CHANGED = PatternFill(
        start_color="FFE699", end_color="FFE699", fill_type="solid"
    )  # Darker Yellow for changed cells
    FILL_HEADER = PatternFill(
        start_color="1F4E79", end_color="1F4E79", fill_type="solid"
    )  # Dark Navy
    FILL_SUBHEADER = PatternFill(
        start_color="D9E1F2", end_color="D9E1F2", fill_type="solid"
    )  # Light Slate

    # Fonts
    FONT_TITLE = Font(name="Segoe UI", size=16, bold=True, color="1F4E79")
    FONT_HEADER = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    FONT_SUBHEADER = Font(name="Segoe UI", size=11, bold=True, color="1F4E79")
    FONT_BOLD = Font(name="Segoe UI", size=10, bold=True)
    FONT_REGULAR = Font(name="Segoe UI", size=10)
    FONT_STATUS_ADDED = Font(name="Segoe UI", size=10, bold=True, color="276A3C")
    FONT_STATUS_REMOVED = Font(name="Segoe UI", size=10, bold=True, color="C00000")
    FONT_STATUS_MODIFIED = Font(name="Segoe UI", size=10, bold=True, color="B25900")
    FONT_STATUS_UNCHANGED = Font(name="Segoe UI", size=10, color="595959")

    # Borders
    THIN_BORDER = Border(
        left=Side(style="thin", color="D9D9D9"),
        right=Side(style="thin", color="D9D9D9"),
        top=Side(style="thin", color="D9D9D9"),
        bottom=Side(style="thin", color="D9D9D9"),
    )

    def generate_report(
        self,
        diff_result: MenuDiffResult,
        output_target: str | Path | BinaryIO,
    ) -> None:
        """
        Create a styled Excel report workbook from MenuDiffResult.
        """
        wb = openpyxl.Workbook()
        # Remove default sheet
        wb.remove(wb.active)

        # 1. Create Summary Dashboard
        self._build_summary_sheet(wb, diff_result)

        # 2. Build detail sheet for each diffed category/sheet
        for sheet_name, sheet_diff in diff_result.sheets.items():
            self._build_detail_sheet(wb, sheet_name, sheet_diff)

        # Save output
        wb.save(output_target)

    def _build_summary_sheet(
        self, wb: openpyxl.Workbook, diff_result: MenuDiffResult
    ) -> None:
        ws = wb.create_sheet(title="Summary Dashboard", index=0)
        ws.views.sheetView[0].showGridLines = True

        # Title
        ws["A1"] = "KwickPOS Menu Comparison Audit Report"
        ws["A1"].font = self.FONT_TITLE
        ws.row_dimensions[1].height = 25

        # Metadata
        ws["A3"] = "File 1 (Original):"
        ws["B3"] = diff_result.file1_name
        ws["A4"] = "File 2 (Updated):"
        ws["B4"] = diff_result.file2_name
        ws["A5"] = "Generated On:"
        ws["B5"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws["A6"] = "KwickPOS-ID Excluded:"
        ws["B6"] = "Yes" if diff_result.exclude_kwickpos_id else "No"

        for r in range(3, 7):
            ws[f"A{r}"].font = self.FONT_BOLD
            ws[f"B{r}"].font = self.FONT_REGULAR

        # Legend Box
        ws["D3"] = "Status Legend"
        ws["D3"].font = self.FONT_SUBHEADER
        ws["D3"].fill = self.FILL_SUBHEADER
        ws.merge_cells("D3:E3")

        legend_items = [
            (
                "ADDED",
                "🟩 Newly added to Menu 2",
                self.FILL_ADDED,
                self.FONT_STATUS_ADDED,
            ),
            (
                "REMOVED",
                "🟥 Removed from Menu 1",
                self.FILL_REMOVED,
                self.FONT_STATUS_REMOVED,
            ),
            (
                "MODIFIED",
                "🟨 Value changed between versions",
                self.FILL_MODIFIED,
                self.FONT_STATUS_MODIFIED,
            ),
        ]
        for idx, (code, desc, fill, font) in enumerate(legend_items, start=4):
            c1 = ws[f"D{idx}"]
            c2 = ws[f"E{idx}"]
            c1.value = code
            c1.fill = fill
            c1.font = font
            c1.alignment = Alignment(horizontal="center")
            c2.value = desc
            c2.font = self.FONT_REGULAR
            c1.border = self.THIN_BORDER
            c2.border = self.THIN_BORDER

        # Summary Table Header
        start_row = 9
        headers = [
            "Sheet Name",
            "Menu 1 Items",
            "Menu 2 Items",
            "Added",
            "Removed",
            "Modified",
            "Unchanged",
            "Total Changes",
        ]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=start_row, column=col_idx, value=header)
            cell.font = self.FONT_HEADER
            cell.fill = self.FILL_HEADER
            cell.alignment = Alignment(
                horizontal="center" if col_idx > 1 else "left", vertical="center"
            )
            cell.border = self.THIN_BORDER

        ws.row_dimensions[start_row].height = 24

        # Table Rows
        curr_row = start_row + 1
        total_old_all = 0
        total_new_all = 0
        added_all = 0
        removed_all = 0
        modified_all = 0
        unchanged_all = 0

        for sheet_name, sheet_diff in diff_result.sheets.items():
            s = sheet_diff.summary
            total_old_all += s.total_old
            total_new_all += s.total_new
            added_all += s.added
            removed_all += s.removed
            modified_all += s.modified
            unchanged_all += s.unchanged

            values = [
                sheet_name,
                s.total_old,
                s.total_new,
                s.added,
                s.removed,
                s.modified,
                s.unchanged,
                s.total_changes,
            ]
            for col_idx, val in enumerate(values, start=1):
                cell = ws.cell(row=curr_row, column=col_idx, value=val)
                cell.font = self.FONT_REGULAR
                cell.alignment = Alignment(
                    horizontal="center" if col_idx > 1 else "left"
                )
                cell.border = self.THIN_BORDER

                # Soft color highlight on change counts
                if col_idx == 4 and s.added > 0:
                    cell.fill = self.FILL_ADDED
                    cell.font = self.FONT_BOLD
                elif col_idx == 5 and s.removed > 0:
                    cell.fill = self.FILL_REMOVED
                    cell.font = self.FONT_BOLD
                elif col_idx == 6 and s.modified > 0:
                    cell.fill = self.FILL_MODIFIED
                    cell.font = self.FONT_BOLD

            curr_row += 1

        # Total Row
        total_values = [
            "Total",
            total_old_all,
            total_new_all,
            added_all,
            removed_all,
            modified_all,
            unchanged_all,
            added_all + removed_all + modified_all,
        ]
        for col_idx, val in enumerate(total_values, start=1):
            cell = ws.cell(row=curr_row, column=col_idx, value=val)
            cell.font = self.FONT_BOLD
            cell.fill = self.FILL_SUBHEADER
            cell.alignment = Alignment(horizontal="center" if col_idx > 1 else "left")
            cell.border = self.THIN_BORDER

        self._auto_fit_columns(ws)

    def _build_detail_sheet(
        self, wb: openpyxl.Workbook, sheet_name: str, sheet_diff: SheetDiff
    ) -> None:
        title = f"{sheet_name} Diff"[:31]
        ws = wb.create_sheet(title=title)
        ws.views.sheetView[0].showGridLines = True

        headers = ["Diff Status", "Change Details"] + sheet_diff.all_columns

        # Write Header
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = self.FONT_HEADER
            cell.fill = self.FILL_HEADER
            cell.alignment = Alignment(horizontal="left", vertical="center")
            cell.border = self.THIN_BORDER

        ws.row_dimensions[1].height = 24

        status_fonts = {
            DiffStatus.ADDED: self.FONT_STATUS_ADDED,
            DiffStatus.REMOVED: self.FONT_STATUS_REMOVED,
            DiffStatus.MODIFIED: self.FONT_STATUS_MODIFIED,
            DiffStatus.UNCHANGED: self.FONT_STATUS_UNCHANGED,
        }

        # Write Rows
        for row_idx, row_diff in enumerate(sheet_diff.row_diffs, start=2):
            status = row_diff.status

            # Cell 1: Status
            status_cell = ws.cell(row=row_idx, column=1, value=status.value)
            status_cell.font = status_fonts.get(status, self.FONT_REGULAR)
            status_cell.alignment = Alignment(horizontal="center")
            status_cell.border = self.THIN_BORDER

            if status == DiffStatus.ADDED:
                status_cell.fill = self.FILL_ADDED
            elif status == DiffStatus.REMOVED:
                status_cell.fill = self.FILL_REMOVED
            elif status == DiffStatus.MODIFIED:
                status_cell.fill = self.FILL_MODIFIED

            # Cell 2: Change Details Summary
            change_summary = row_diff.changes_summary
            details_cell = ws.cell(row=row_idx, column=2, value=change_summary)
            details_cell.font = self.FONT_REGULAR
            details_cell.border = self.THIN_BORDER

            # Data row mapping: for ADDED/MODIFIED/UNCHANGED use new_data; for REMOVED use old_data
            data_dict = (
                row_diff.new_data if status != DiffStatus.REMOVED else row_diff.old_data
            )
            changed_field_names = {f.field_name: f for f in row_diff.field_diffs}

            for col_idx, col_name in enumerate(sheet_diff.all_columns, start=3):
                cell = ws.cell(row=row_idx, column=col_idx)
                val = data_dict.get(col_name)

                # Format specific modified cells
                if status == DiffStatus.MODIFIED and col_name in changed_field_names:
                    fd = changed_field_names[col_name]
                    # Display Side-by-side: "Old -> New"
                    old_display = "" if fd.old_value is None else str(fd.old_value)
                    new_display = "" if fd.new_value is None else str(fd.new_value)
                    cell.value = f"{old_display} ➔ {new_display}"
                    cell.fill = self.FILL_CELL_CHANGED
                    cell.font = self.FONT_BOLD
                else:
                    cell.value = "" if val is None else val
                    cell.font = self.FONT_REGULAR
                    if status == DiffStatus.ADDED:
                        cell.fill = self.FILL_ADDED
                    elif status == DiffStatus.REMOVED:
                        cell.fill = self.FILL_REMOVED

                cell.border = self.THIN_BORDER

        # Freeze top header row
        ws.freeze_panes = "A2"
        self._auto_fit_columns(ws)

    def _auto_fit_columns(self, ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
        """Automatically adjust column widths based on maximum contents."""
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                if cell.value is not None:
                    # Treat multiline or long strings reasonably
                    first_line = str(cell.value).split("\n")[0]
                    max_len = max(max_len, len(first_line))
            # Set reasonable min/max width
            width = min(max(max_len + 3, 12), 45)
            ws.column_dimensions[col_letter].width = width
