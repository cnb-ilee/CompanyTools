---
name: kwickpos-menu-diff
version: 1.0.0
description: Compare two KwickPOS menu export spreadsheets (.xlsx) across categories, items, and modifiers, generating color-coded Excel audit reports or exploring diffs interactively.
---

# KwickPOS Menu Diff Workflow

Use this skill when comparing two KwickPOS menu export spreadsheets (baseline vs. updated) to audit additions, removals, price adjustments, tax changes, kitchen printer routing, and modifier updates.

## Core Principles & Guardrails

1. **Exclude `KwickPOS-ID` by default:** Baseline exports often have blank internal IDs while updated exports have populated integer IDs. Keeping `KwickPOS-ID` marks nearly every matching row as modified. Keep `exclude_kwickpos_id=True` unless the user explicitly asks to compare internal database IDs.
2. **Use `common_columns` comparison mode by default:** POS export schemas evolve over time (e.g., adding `Cost` or `Vendor Name` columns). `common_columns` compares only shared fields so schema additions do not flag every row as modified, while still surfacing new/dropped columns in sheet metadata.
3. **Never commit `.xlsx` or `.xls` files:** Spreadsheets (including input exports and generated audit reports) contain client menu data and must stay untracked via `.gitignore`.
4. **Composite primary key matching:** Rows are matched by business keys rather than row numbers:
   - `Category` -> `["Category Name"]`
   - `Items` -> `["Category Name", "Item Name"]`
   - `Global Modifiers` -> `["Group Name", "Modifier Name"]`
   - `Special Requests` -> `["Group Name", "Name"]`

## Running Comparisons

### Command-Line Interface (CLI)
```powershell
# Using the installed console script (from .venv)
diff-pos-menus Diff1.xlsx Diff2.xlsx -o menu_diff_report.xlsx

# Or via module entrypoint
python -m diff_pos_menus Diff1.xlsx Diff2.xlsx -o menu_diff_report.xlsx

# Include KwickPOS-ID or flag all schema column differences
diff-pos-menus Diff1.xlsx Diff2.xlsx --include-id --compare-mode all_columns
```

### Interactive Web UI (Streamlit)
```powershell
streamlit run src/diff_pos_menus/app.py
```

## Interpreting Results

- **Added (Green):** Exists in the updated menu only.
- **Removed (Red):** Exists in the baseline menu only.
- **Modified (Yellow):** Exists in both menus with one or more differing normalized field values (`Old ➔ New` in Excel).
- **Unchanged:** All compared fields are semantically equal after whitespace trimming, empty-cell canonicalization, and currency/float normalization (`1e-5` tolerance).
