"""Interactive Streamlit application for comparing KwickPOS menu export spreadsheets."""
import io
from pathlib import Path
import pandas as pd
import streamlit as st

from src.parsers.kwickpos_parser import KwickPOSParser
from src.engine.comparator import MenuComparator
from src.reporters.excel_reporter import ExcelDiffReporter
from src.engine.models import DiffStatus, MenuDiffResult

# Page configuration
st.set_page_config(
    page_title="Diff POS Menus | KwickPOS Comparison Tool",
    page_icon="🍱",
    layout="wide",
)

# Custom Styling
st.markdown(
    """
    <style>
    .metric-card {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 16px;
        border-left: 5px solid #1F4E79;
        margin-bottom: 12px;
    }
    
    /* Multiselect Tag Boxes - Streamlit 1.65+ native and BaseWeb */
    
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

st.title("🍱 KwickPOS Menu Comparison Tool")
st.caption("Accurately compare two KwickPOS menu exports and track added, removed, and modified items, categories, and modifiers.")

# Sidebar Controls
st.sidebar.header("📁 Menu Upload")

file1 = st.sidebar.file_uploader(
    "Original Menu (Baseline / Diff 1)",
    type=["xlsx", "xls"],
    help="Upload the initial menu export",
)
file2 = st.sidebar.file_uploader(
    "Updated Menu (New / Diff 2)",
    type=["xlsx", "xls"],
    help="Upload the new menu export to compare against",
)

# Quick Demo button if files exist locally
diff1_local = Path("Diff1.xlsx")
diff2_local = Path("Diff2.xlsx")
use_demo = False

if not file1 and not file2 and diff1_local.exists() and diff2_local.exists():
    if st.sidebar.button("📂 Load Workspace Test Files (Diff1.xlsx & Diff2.xlsx)"):
        st.session_state["use_demo"] = True

if st.session_state.get("use_demo"):
    file1_source = diff1_local
    file2_source = diff2_local
    file1_name = "Diff1.xlsx"
    file2_name = "Diff2.xlsx"
    st.sidebar.info("Using workspace files: Diff1.xlsx & Diff2.xlsx")
elif file1 and file2:
    file1_source = file1
    file2_source = file2
    file1_name = file1.name
    file2_name = file2.name
else:
    file1_source = None
    file2_source = None
    file1_name = ""
    file2_name = ""

st.sidebar.markdown("---")
st.sidebar.header("⚙️ Comparison Settings")

exclude_kwickpos_id = st.sidebar.checkbox(
    "Exclude 'KwickPOS-ID' column",
    value=True,
    help="Recommended. Prevents internal database ID mismatches from marking all items as modified.",
)

compare_mode = st.sidebar.selectbox(
    "Comparison Mode",
    options=["common_columns", "all_columns"],
    index=0,
    format_func=lambda x: "Compare Common Columns (Ignore newly added columns)" if x == "common_columns" else "Compare All Columns (Flag missing columns as changed)",
)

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

status_filter = st.sidebar.multiselect(
    "Filter by Status",
    options=["ADDED", "REMOVED", "MODIFIED", "UNCHANGED"],
    default=["ADDED", "REMOVED", "MODIFIED"],
    format_func=lambda x: STATUS_DISPLAY.get(x, x),
)



if not file1_source or not file2_source:
    st.info("👈 Please upload both menu files in the sidebar, or click **'Load Workspace Test Files'** to begin.")
    st.stop()


# Run Comparison Engine
@st.cache_data(show_spinner="Analyzing and comparing menus...")
def run_diff(f1, f2, f1_name, f2_name, exclude_id, mode) -> MenuDiffResult:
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


# Read bytes if UploadedFile or path
f1_input = file1_source.read_bytes() if hasattr(file1_source, "read_bytes") else file1_source.getvalue()
f2_input = file2_source.read_bytes() if hasattr(file2_source, "read_bytes") else file2_source.getvalue()

diff_result = run_diff(
    io.BytesIO(f1_input),
    io.BytesIO(f2_input),
    file1_name,
    file2_name,
    exclude_kwickpos_id,
    compare_mode,
)

# Top Metrics Bar
col_m1, col_m2, col_m3, col_m4, col_m5 = st.columns(5)
with col_m1:
    st.metric("Total Changes", diff_result.total_changes)
with col_m2:
    items_summary = diff_result.sheets.get("Items", None)
    st.metric("Items Added", f"🟩 {items_summary.summary.added if items_summary else 0}")
with col_m3:
    st.metric("Items Removed", f"🟥 {items_summary.summary.removed if items_summary else 0}")
with col_m4:
    st.metric("Items Modified", f"🟨 {items_summary.summary.modified if items_summary else 0}")
with col_m5:
    st.metric("Items Unchanged", f"⬜ {items_summary.summary.unchanged if items_summary else 0}")

# Download Excel Report Button
buffer = io.BytesIO()
reporter = ExcelDiffReporter()
reporter.generate_report(diff_result, buffer)
buffer.seek(0)

st.download_button(
    label="📥 Download Color-Coded Excel Audit Report (.xlsx)",
    data=buffer,
    file_name=f"POS_Menu_Diff_{file1_name}_vs_{file2_name}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True,
)

st.markdown("---")

# Sheet Tabs
sheet_names = list(diff_result.sheets.keys())
tabs = st.tabs([f"📋 {s}" for s in sheet_names] + ["🔍 Change Details Drilldown"])

for idx, sheet_name in enumerate(sheet_names):
    with tabs[idx]:
        sheet_diff = diff_result.sheets[sheet_name]
        s = sheet_diff.summary

        st.write(
            f"**Total in Menu 1:** {s.total_old} | **Total in Menu 2:** {s.total_new} | "
            f"**Added:** {s.added} | **Removed:** {s.removed} | **Modified:** {s.modified} | **Unchanged:** {s.unchanged}"
        )

        if sheet_diff.columns_only_in_new:
            st.info(f"ℹ️ New columns present only in {file2_name}: {', '.join(sheet_diff.columns_only_in_new)}")

        # Build display table
        table_rows = []
        for r in sheet_diff.row_diffs:
            if r.status.value not in status_filter:
                continue

            row_data = {
                "Status": TABLE_STATUS_DISPLAY.get(r.status.value, r.status.value),
                "Changes": r.changes_summary,
            }


            # Populate data fields
            source_dict = r.new_data if r.status != DiffStatus.REMOVED else r.old_data
            for col in sheet_diff.all_columns:
                row_data[col] = source_dict.get(col, "")
            table_rows.append(row_data)

        if table_rows:
            df_display = pd.DataFrame(table_rows)

            # Search bar
            search_query = st.text_input(f"Search within {sheet_name}:", key=f"search_{sheet_name}")
            if search_query:
                mask = df_display.astype(str).apply(lambda row: row.str.contains(search_query, case=False).any(), axis=1)
                df_display = df_display[mask]

            st.dataframe(df_display, use_container_width=True, hide_index=True)
        else:
            st.write("No items match the current status filter.")

# Tab: Change Details Drilldown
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
        st.write(f"Showing **{len(modified_items)}** modified entries across all sheets:")
        for s_name, r in modified_items:
            with st.expander(f"[{s_name}] {r.pk_display} — ({len(r.field_diffs)} changes)"):
                diff_rows = [
                    {
                        "Field": f.field_name,
                        "Original Value (Menu 1)": f.old_value,
                        "Updated Value (Menu 2)": f.new_value,
                    }
                    for f in r.field_diffs
                ]
                st.table(pd.DataFrame(diff_rows))
