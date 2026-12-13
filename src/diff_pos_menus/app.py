"""Interactive Streamlit application for comparing KwickPOS menu export spreadsheets.

================================================================================
STREAMLIT ARCHITECTURE & EXECUTION MODEL OVERVIEW:
--------------------------------------------------------------------------------
If you are new to Streamlit, here is the essential mental model:

1. Top-to-Bottom Execution:
   Unlike traditional desktop GUIs (Tkinter, PyQt) or event-driven frameworks (Flask,
   FastAPI, React), a Streamlit script executes completely from TOP to BOTTOM
   every single time the user interacts with any widget (e.g., clicking a button,
   uploading a file, toggling a checkbox, or selecting a filter).

2. Declarative UI:
   You don't attach event listeners or manage a DOM tree manually. Instead, you call
   functions like `st.selectbox()` or `st.file_uploader()`. These functions render the
   UI widget AND immediately return the widget's current user-selected value.

3. Flow Control with st.stop():
   Because the script runs sequentially from the top, we can use `st.stop()` as an early
   exit. If the user hasn't uploaded both files yet, `st.stop()` halts further execution
   so the rest of the script (parsing, diffing, table rendering) never runs on empty data.

4. Caching with @st.cache_data:
   Because the entire script re-executes on every user click, running computationally
   expensive operations (like reading large Excel files and computing thousands of diffs)
   would make the app sluggish. We decorate the comparison function with `@st.cache_data`.
   Streamlit hashes the input parameters (file bytes, settings) and returns the cached
   result instantaneously on subsequent runs unless the inputs actually change!

5. In-Memory File Generation:
   Instead of writing temporary files to the server's hard drive, we generate the Excel
   diff report directly into an in-memory buffer (`io.BytesIO()`) and pass it to
   `st.download_button()`. This ensures the application remains stateless and clean.
================================================================================
"""

import io
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Ensure `src/` is on sys.path when launched via `streamlit run src/diff_pos_menus/app.py`
_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)

from diff_pos_menus.engine.comparator import MenuComparator
from diff_pos_menus.engine.models import DiffStatus, MenuDiffResult
from diff_pos_menus.parsers.kwickpos_parser import KwickPOSParser
from diff_pos_menus.reporters.excel_reporter import ExcelDiffReporter

# -----------------------------------------------------------------------------
# 1. PAGE CONFIGURATION
# -----------------------------------------------------------------------------
# NOTE: `st.set_page_config` MUST be the very first Streamlit command executed
# in your script (before any other `st.*` calls).
# - `page_title`: Appears in the browser tab title.
# - `page_icon`: Favicon for the browser tab (can be an emoji or image path).
# - `layout="wide"`: Expands the app canvas to use the full horizontal browser width
#   rather than a narrow centered column, ideal for side-by-side data tables.
st.set_page_config(
    page_title="Diff POS Menus | KwickPOS Comparison Tool",
    page_icon="🍱",
    layout="wide",
)

# -----------------------------------------------------------------------------
# 2. CUSTOM CSS INJECTION (STREAMLIT STYLING HOOKS)
# -----------------------------------------------------------------------------
# Streamlit provides built-in styling, but allows injecting raw CSS via
# `st.markdown("<style>...</style>", unsafe_allow_html=True)`.
#
# WHY THIS CSS IS NEEDED:
# By default, Streamlit renders multi-select pill tags using its primary theme color
# (which defaults to red/coral `#FF4B4B`). This caused all status tags
# ("Added", "Removed", "Modified") to look identically red!
#
# HOW THIS CSS WORKS:
# In Streamlit 1.65+, multiselect tag chips are rendered using styled components with
# the HTML attribute `[data-tag]` inside `[data-testid="stMultiSelectTagsContainer"]`.
# Each tag also carries an `[aria-label]` attribute containing the tag's text
# (e.g. `aria-label="Added"`), and an inner `<span>` with `title="Added"`.
#
# Using modern CSS attribute selectors and the `:has()` pseudo-class, we target each
# specific tag and override its `background-color`, `border`, `color`, and SVG icon fills
# using `!important` to take precedence over Streamlit's Emotion CSS rules:
#   - Added: Solid Green (#28a745)
#   - Removed: Solid Red (#dc3545)
#   - Modified: Solid Warm Amber/Yellow (#d97706)
#   - Unchanged: Solid Slate Gray (#6c757d)
st.markdown(
    """
    <style>
    /* Metric Card Styling: Left navy accent bar with soft gray card background */
    .metric-card {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 16px;
        border-left: 5px solid #1F4E79;
        margin-bottom: 12px;
    }
    
    /* =========================================================================
       MULTISELECT STATUS TAG OVERRIDES (Targeting Streamlit 1.65+ & BaseWeb DOM)
       ========================================================================= */

    /* ADDED -> Entire Box Solid Green */
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Added" i],
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Added" i]),
    span[data-tag][aria-label*="Added" i],
    span[data-tag]:has([title*="Added" i]),
    span[data-baseweb="tag"][aria-label*="Added" i],
    span[data-baseweb="tag"]:has([title*="Added" i]),
    .e1kig3hy3[aria-label*="Added" i],
    .e1kig3hy3:has([title*="Added" i]) {
        background-color: #28a745 !important;
        background: #28a745 !important;
        border: 1px solid #1e7e34 !important;
        color: #ffffff !important;
    }
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Added" i] *,
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Added" i]) *,
    span[data-tag][aria-label*="Added" i] *,
    span[data-tag]:has([title*="Added" i]) * {
        color: #ffffff !important;
        fill: #ffffff !important;
        stroke: #ffffff !important;
        font-weight: 600 !important;
    }

    /* REMOVED -> Entire Box Solid Red */
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Removed" i],
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Removed" i]),
    span[data-tag][aria-label*="Removed" i],
    span[data-tag]:has([title*="Removed" i]),
    span[data-baseweb="tag"][aria-label*="Removed" i],
    span[data-baseweb="tag"]:has([title*="Removed" i]),
    .e1kig3hy3[aria-label*="Removed" i],
    .e1kig3hy3:has([title*="Removed" i]) {
        background-color: #dc3545 !important;
        background: #dc3545 !important;
        border: 1px solid #bd2130 !important;
        color: #ffffff !important;
    }
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Removed" i] *,
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Removed" i]) *,
    span[data-tag][aria-label*="Removed" i] *,
    span[data-tag]:has([title*="Removed" i]) * {
        color: #ffffff !important;
        fill: #ffffff !important;
        stroke: #ffffff !important;
        font-weight: 600 !important;
    }

    /* MODIFIED -> Entire Box Solid Yellow / Amber */
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Modified" i],
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Modified" i]),
    span[data-tag][aria-label*="Modified" i],
    span[data-tag]:has([title*="Modified" i]),
    span[data-baseweb="tag"][aria-label*="Modified" i],
    span[data-baseweb="tag"]:has([title*="Modified" i]),
    .e1kig3hy3[aria-label*="Modified" i],
    .e1kig3hy3:has([title*="Modified" i]) {
        background-color: #d97706 !important;
        background: #d97706 !important;
        border: 1px solid #b45309 !important;
        color: #ffffff !important;
    }
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Modified" i] *,
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Modified" i]) *,
    span[data-tag][aria-label*="Modified" i] *,
    span[data-tag]:has([title*="Modified" i]) * {
        color: #ffffff !important;
        fill: #ffffff !important;
        stroke: #ffffff !important;
        font-weight: 600 !important;
    }

    /* UNCHANGED -> Entire Box Slate Gray */
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Unchanged" i],
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Unchanged" i]),
    span[data-tag][aria-label*="Unchanged" i],
    span[data-tag]:has([title*="Unchanged" i]),
    span[data-baseweb="tag"][aria-label*="Unchanged" i],
    span[data-baseweb="tag"]:has([title*="Unchanged" i]),
    .e1kig3hy3[aria-label*="Unchanged" i],
    .e1kig3hy3:has([title*="Unchanged" i]) {
        background-color: #6c757d !important;
        background: #6c757d !important;
        border: 1px solid #545b62 !important;
        color: #ffffff !important;
    }
    [data-testid="stMultiSelectTagsContainer"] [data-tag][aria-label*="Unchanged" i] *,
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:has([title*="Unchanged" i]) *,
    span[data-tag][aria-label*="Unchanged" i] *,
    span[data-tag]:has([title*="Unchanged" i]) * {
        color: #ffffff !important;
        fill: #ffffff !important;
        stroke: #ffffff !important;
        font-weight: 600 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# 3. HEADER SECTION
# -----------------------------------------------------------------------------
st.title("🍱 KwickPOS Menu Comparison Tool")
st.caption(
    "Accurately compare two KwickPOS menu exports and track added, removed, and modified items, categories, and modifiers."
)

# -----------------------------------------------------------------------------
# 4. SIDEBAR: FILE UPLOADS
# -----------------------------------------------------------------------------
# `st.sidebar.*`: Any method called on `st.sidebar` places the widget inside the
# collapsible left-hand sidebar drawer rather than the main page content area.
st.sidebar.header("📁 Menu Upload")

# File Uploader 1: Baseline / Original menu export.
# - `type=["xlsx", "xls"]`: Restricts the file picker to Excel workbooks.
# - `accept_multiple_files=False`: Explicitly locks the uploader to accept strictly 1 file.
#   In the browser, this displays "Drag and drop a file here" and "Browse file" (singular).
# - `key="original_menu_file"`: An explicit string ID that stabilizes this widget across
#   reruns and preserves its state.
file1 = st.sidebar.file_uploader(
    "Original Menu (Baseline)",
    type=["xlsx", "xls"],
    accept_multiple_files=False,
    key="original_menu_file",
    help="Upload exactly one Excel export (.xlsx, .xls) for the baseline menu",
)
# If a file has been selected, show a confirmation caption below the uploader box.
if file1:
    st.sidebar.caption(f"📄 Selected: **{file1.name}**")

# File Uploader 2: Updated / New menu export.
file2 = st.sidebar.file_uploader(
    "Updated Menu (New)",
    type=["xlsx", "xls"],
    accept_multiple_files=False,
    key="updated_menu_file",
    help="Upload exactly one Excel export (.xlsx, .xls) for the updated menu",
)
if file2:
    st.sidebar.caption(f"📄 Selected: **{file2.name}**")

# Divider line in the sidebar for clean visual separation
st.sidebar.markdown("---")

# -----------------------------------------------------------------------------
# 5. SIDEBAR: COMPARISON SETTINGS & FILTERS
# -----------------------------------------------------------------------------
st.sidebar.header("⚙️ Comparison Settings")

# Checkbox: Exclude 'KwickPOS-ID' column
# - `value=True`: Checked by default.
# Why: KwickPOS internal database IDs can be blank in older exports or re-assigned
# in newer databases. Excluding them prevents every single item from being flagged as
# "modified" simply because an internal database sequence number changed.
exclude_kwickpos_id = st.sidebar.checkbox(
    "Exclude 'KwickPOS-ID' column",
    value=True,
    help="Recommended. Prevents internal database ID mismatches from marking all items as modified.",
)

# Selectbox: Comparison Mode
# - `common_columns`: Compares only fields that exist in BOTH files (e.g. if Diff2
#   has a new "Cost" column not present in Diff1, it won't mark all rows as modified).
# - `all_columns`: Flags missing columns as changes across every row.
# - `format_func`: Allows transforming internal technical option keys ("common_columns")
#   into human-readable explanatory descriptions in the UI dropdown.
compare_mode = st.sidebar.selectbox(
    "Comparison Mode",
    options=["common_columns", "all_columns"],
    index=0,
    format_func=lambda x: (
        "Compare Common Columns (Ignore newly added columns)"
        if x == "common_columns"
        else "Compare All Columns (Flag missing columns as changed)"
    ),
)

# Label mappings:
# `STATUS_DISPLAY`: Clean labels for the multiselect chips (e.g., "Added ✕").
# `TABLE_STATUS_DISPLAY`: Rich badge labels with colored emojis for data table cells.
STATUS_DISPLAY = {
    "ADDED": "Added",
    "REMOVED": "Removed",
    "MODIFIED": "Modified",
    "UNCHANGED": "Unchanged",
}

TABLE_STATUS_DISPLAY = {
    "ADDED": "🟩 Added",
    "REMOVED": "🟥 Removed",
    "MODIFIED": "🟨 Modified",
    "UNCHANGED": "⬜ Unchanged",
}

# Multiselect: Filter by Status
# Allows users to filter table rows by their diff state.
# By default, only differences (ADDED, REMOVED, MODIFIED) are checked so the user
# immediately sees what changed without being flooded by unchanged items.
status_filter = st.sidebar.multiselect(
    "Filter by Status",
    options=["ADDED", "REMOVED", "MODIFIED", "UNCHANGED"],
    default=["ADDED", "REMOVED", "MODIFIED"],
    format_func=lambda x: STATUS_DISPLAY.get(x, x),
)

# -----------------------------------------------------------------------------
# 6. INPUT VALIDATION & GUARD CLAUSE
# -----------------------------------------------------------------------------
# Defensive check: Ensure `file1` and `file2` are single file objects, not lists.
if isinstance(file1, list):
    file1 = file1[0] if file1 else None
if isinstance(file2, list):
    file2 = file2[0] if file2 else None

# If either file has not yet been uploaded, display a friendly instructional banner
# and call `st.stop()`.
#
# STREAMLIT TIP: `st.stop()` interrupts script execution immediately. The code below
# this block will NOT execute until the user uploads both files and triggers a rerun.
if not file1 or not file2:
    st.info("👈 Please upload both menu files in the sidebar to begin.")
    st.stop()

# Store file names for display and export filenames
file1_name = file1.name
file2_name = file2.name

# -----------------------------------------------------------------------------
# 7. CACHED COMPARISON ENGINE EXECUTION
# -----------------------------------------------------------------------------
# `@st.cache_data`: Caches the returned `MenuDiffResult` in memory.
# When a user clicks a filter, searches a keyword, or toggles an expander, Streamlit
# re-runs this script from line 1. Thanks to `@st.cache_data`, Streamlit skips
# re-parsing the Excel files and immediately reuses the previously computed diff result!
#
# `show_spinner="Analyzing and comparing menus..."`: Automatically displays an animated
# loading spinner while the function is executing.
@st.cache_data(show_spinner="Analyzing and comparing menus...")
def run_diff(f1, f2, f1_name, f2_name, exclude_id, mode) -> MenuDiffResult:
    """
    Load both Excel workbooks, parse their sheets into dataframes, and run the diff engine.
    """
    parser = KwickPOSParser(exclude_kwickpos_id=exclude_id)
    m1 = parser.load_workbook(f1)
    m2 = parser.load_workbook(f2)
    comparator = MenuComparator(parser=parser)
    return comparator.compare_menus(
        menu1=m1,
        menu2=m2,
        file1_name=f1_name,
        file2_name=f2_name,
        exclude_kwickpos_id=exclude_id,
        compare_mode=mode,
    )


# Read uploaded files into memory bytes and pass as in-memory streams (`io.BytesIO`)
f1_input = file1.getvalue()
f2_input = file2.getvalue()

diff_result = run_diff(
    io.BytesIO(f1_input),
    io.BytesIO(f2_input),
    file1.name,
    file2.name,
    exclude_kwickpos_id,
    compare_mode,
)

# -----------------------------------------------------------------------------
# 8. TOP METRICS DASHBOARD
# -----------------------------------------------------------------------------
# `st.columns(5)`: Splits the horizontal space into 5 responsive columns side-by-side.
# We render executive KPI cards (`st.metric`) summarizing high-level counts.
col_m1, col_m2, col_m3, col_m4, col_m5 = st.columns(5)
with col_m1:
    st.metric("Total Changes", diff_result.total_changes)
with col_m2:
    items_summary = diff_result.sheets.get("Items", None)
    st.metric(
        "Items Added", f"🟩 {items_summary.summary.added if items_summary else 0}"
    )
with col_m3:
    st.metric(
        "Items Removed", f"🟥 {items_summary.summary.removed if items_summary else 0}"
    )
with col_m4:
    st.metric(
        "Items Modified", f"🟨 {items_summary.summary.modified if items_summary else 0}"
    )
with col_m5:
    st.metric(
        "Items Unchanged",
        f"⬜ {items_summary.summary.unchanged if items_summary else 0}",
    )

# -----------------------------------------------------------------------------
# 9. EXCEL AUDIT REPORT GENERATION & DOWNLOAD BUTTON
# -----------------------------------------------------------------------------
# We generate the styled, color-coded multi-sheet Excel spreadsheet using openpyxl
# and write the bytes into an in-memory buffer (`io.BytesIO`).
buffer = io.BytesIO()
reporter = ExcelDiffReporter()
reporter.generate_report(diff_result, buffer)
buffer.seek(0)  # Rewind buffer stream position to the beginning before download

# `st.download_button`: Renders a download button in the browser. When clicked,
# the browser directly saves the file without requiring any server-side disk storage.
st.download_button(
    label="📥 Download Color-Coded Excel Audit Report (.xlsx)",
    data=buffer,
    file_name=f"POS_Menu_Diff_{file1_name}_vs_{file2_name}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True,
)

st.markdown("---")

# -----------------------------------------------------------------------------
# 10. TABBED DATA EXPLORER & DRILLDOWN
# -----------------------------------------------------------------------------
# `st.tabs`: Creates clean tabbed views for each sheet found in the menus
# (e.g. Category, Items, Global Modifiers) plus a dedicated Change Details drilldown.
sheet_names = list(diff_result.sheets.keys())
tabs = st.tabs([f"📋 {s}" for s in sheet_names] + ["🔍 Change Details Drilldown"])

# Iterate through each menu sheet and render its dedicated comparison tab
for idx, sheet_name in enumerate(sheet_names):
    with tabs[idx]:
        sheet_diff = diff_result.sheets[sheet_name]
        s = sheet_diff.summary

        # Sheet-level count summary banner
        st.write(
            f"**Total in Menu 1:** {s.total_old} | **Total in Menu 2:** {s.total_new} | "
            f"**Added:** {s.added} | **Removed:** {s.removed} | **Modified:** {s.modified} | **Unchanged:** {s.unchanged}"
        )

        # Informational alert if the new menu contains brand-new schema columns
        if sheet_diff.columns_only_in_new:
            st.info(
                f"ℹ️ New columns present only in {file2_name}: {', '.join(sheet_diff.columns_only_in_new)}"
            )

        # Build tabular data for display
        table_rows = []
        for r in sheet_diff.row_diffs:
            # Skip rows whose status is unchecked in the sidebar `status_filter`
            if r.status.value not in status_filter:
                continue

            row_data = {
                "Status": TABLE_STATUS_DISPLAY.get(r.status.value, r.status.value),
                "Changes": r.changes_summary,
            }

            # Populate data fields from new_data (or old_data if item was removed)
            source_dict = r.new_data if r.status != DiffStatus.REMOVED else r.old_data
            for col in sheet_diff.all_columns:
                row_data[col] = source_dict.get(col, "")
            table_rows.append(row_data)

        if table_rows:
            df_display = pd.DataFrame(table_rows)

            # Interactive search filter within this specific sheet
            search_query = st.text_input(
                f"Search within {sheet_name}:", key=f"search_{sheet_name}"
            )
            if search_query:
                mask = df_display.astype(str).apply(
                    lambda row, query=search_query: row.str.contains(
                        query, case=False
                    ).any(),
                    axis=1,
                )
                df_display = df_display[mask]

            # `st.dataframe`: Renders an interactive, scrollable, sortable data table
            # - `use_container_width=True`: Stretches table across the full container.
            # - `hide_index=True`: Hides default pandas 0-based integer row index numbers.
            st.dataframe(df_display, use_container_width=True, hide_index=True)
        else:
            st.write("No items match the current status filter.")

# Tab: Change Details Drilldown
# This tab isolates all modified entities and provides collapsible before/after cards.
with tabs[-1]:
    st.subheader("Field-by-Field Modification Drilldown")
    modified_items = []
    for s_name, s_diff in diff_result.sheets.items():
        for r in s_diff.row_diffs:
            if r.status == DiffStatus.MODIFIED:
                modified_items.append((s_name, r))

    if not modified_items:
        st.success("No modified items found!")
    else:
        st.write(
            f"Showing **{len(modified_items)}** modified entries across all sheets:"
        )
        for s_name, r in modified_items:
            # `st.expander`: A collapsible container that expands on click.
            # Displays the exact fields that changed side-by-side with original vs updated values.
            with st.expander(
                f"[{s_name}] {r.pk_display} — ({len(r.field_diffs)} changes)"
            ):
                diff_rows = [
                    {
                        "Field": f.field_name,
                        "Original Value (Menu 1)": f.old_value,
                        "Updated Value (Menu 2)": f.new_value,
                    }
                    for f in r.field_diffs
                ]
                st.table(pd.DataFrame(diff_rows))
