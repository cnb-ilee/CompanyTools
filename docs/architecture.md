# Engineering Architecture & Project Roadmap: KwickPOS Menu Diff Engine

## 1. Executive Summary

The **Diff POS Menus** project is designed to solve a critical operational challenge in restaurant management: accurately identifying, reviewing, and auditing discrepancies between two KwickPOS menu export spreadsheets. 

Menu updates often involve subtle but costly changes—such as unintended price variations, modified modifier groups, re-routed kitchen printers, or missing category assignments. This system provides an automated, deterministic comparison engine paired with intuitive reporting (color-coded Excel diffs and an interactive UI) to safeguard restaurant data integrity.

---

## 2. Technical Architecture & Design Decisions

### 2.1 Core Architectural Principles
- **Schema-Resilient Ingestion:** Handle varying export layouts, multi-sheet workbooks, header naming discrepancies, and mixed data types (e.g., currency symbols, floating point drift, trailing whitespace).
- **Deterministic Delta Computation:** Compare menus across multiple hierarchical layers:
  1. Category / Department Level
  2. Item Level (Base items, Pricing tiers, Tax rates, Printer stations)
  3. Modifier Groups & Option Levels (Linked modifiers, min/max selection rules, upcharge differences)
- **Extensible Output Generators:** Decouple diff engine logic from presentation adapters (Excel with OpenPyXL formatting, JSON/CLI reports, and Streamlit/Web interactive views).

### 2.2 Tech Stack
| Component | Technology | Rationale |
| :--- | :--- | :--- |
| **Language** | Python 3.10+ | Fast data manipulation, rich ecosystem for tabular analysis. |
| **Data Processing** | `pandas`, `openpyxl` | Ingestion, data cleaning, multi-sheet Excel generation with cell-level styling. |
| **Data Validation** | `pydantic` | Strict typing and validation for POS menu entity models. |
| **Interactive UI** | `streamlit` | Rapid, Python-native interactive dashboard for drag-and-drop file comparison and visual exploration. |
| **Testing & CI** | `pytest`, `ruff` | Automated unit testing on sample datasets and linting. |

---

## 3. Data Schema & Domain Model

KwickPOS menu exports typically feature either single-sheet flat tables or multi-sheet workbooks containing:

```mermaid
classDiagram
    class MenuComparison {
        +String file_a_name
        +String file_b_name
        +DateTime comparison_date
        +SummaryMetrics metrics
        +List~CategoryDiff~ category_diffs
        +List~ItemDiff~ item_diffs
        +List~ModifierDiff~ modifier_diffs
    }

    class ItemDiff {
        +String item_id_or_name
        +DiffStatus status
        +Map changed_fields
        +List~ModifierDelta~ modifier_changes
    }

    class DiffStatus {
        <<enumeration>>
        ADDED
        REMOVED
        MODIFIED
        UNCHANGED
    }

    MenuComparison --> ItemDiff
    ItemDiff --> DiffStatus
```

### Key Data Normalization Points
- **Price Normalization:** Strip currency symbols (`$`, `USD`), parse string decimals into exact float types with epsilon tolerance (`1e-5`) to avoid precision loss.
- **Text Canonicalization:** Trim leading/trailing whitespace, canonicalize empty cells (`None`, `NaN`, `""`, whitespace), and convert integer-valued floats (`1.0` -> `"1"`).
- **Identity Resolution:** Support composite primary keys when unique item IDs are absent or excluded (e.g., `(Category, Item Name)` or `(Group Name, Modifier Name)`).

---

## 4. Phased Implementation Roadmap

### Phase 1: Ingestion & Schema Discovery ✅ COMPLETED
- **Objectives:**
  - Inspect sample KwickPOS exports (`Diff1.xlsx` and `Diff2.xlsx`) to establish exact sheet names, column headers, and data formats.
  - Build the parser module (`src/diff_pos_menus/parsers/kwickpos_parser.py`) to extract clean dataframes for items, categories, and modifiers.
  - Add explicit toggle to exclude `KwickPOS-ID` column.
- **Key Findings:**
  - `Diff1.xlsx` has blank `KwickPOS-ID` column, while `Diff2.xlsx` has assigned integer IDs. Excluding `KwickPOS-ID` prevents false-positive modifications across all rows.
  - `Diff2.xlsx` contains additional schema columns (`Cost`, `Vendor Name`).

### Phase 2: Diff Engine Core Logic ✅ COMPLETED
- **Objectives:**
  - Develop the comparison engine (`src/diff_pos_menus/engine/comparator.py`) and data models (`src/diff_pos_menus/engine/models.py`).
  - Added support for `common_columns` comparison mode (isolating item-level attribute deltas from table-level column additions).
  - Verified on `Diff1.xlsx` vs `Diff2.xlsx`:
    - **Category:** 13 unchanged (0 added, 0 removed, 0 modified)
    - **Items:** 20 added, 29 removed, 45 modified, 87 unchanged
    - **Global Modifiers:** 10 unchanged when `KwickPOS-ID` is excluded

### Phase 3: Reporting & Excel Export Generator ✅ COMPLETED
- **Objectives:**
  - Build `src/diff_pos_menus/reporters/excel_reporter.py` to produce a high-fidelity audit workbook.
  - Summary Dashboard sheet with metrics table, column diff alerts, and color legend.
  - Multi-sheet detail views with green/red row highlights and yellow modified cell highlights (`Old ➔ New`).

### Phase 4: Interactive Web Interface (Streamlit) ✅ COMPLETED
- **Objectives:**
  - Build an easy-to-use GUI for non-technical users (`src/diff_pos_menus/app.py`).
  - Dual single-file drag-and-drop uploaders, `Exclude 'KwickPOS-ID'` toggle, color-coded status filters, search bars, and one-click Excel download.

### Phase 5: Testing & Quality Assurance ✅ COMPLETED
- **Objectives:**
  - Package project with `pyproject.toml`, console script (`diff-pos-menus`), module CLI (`src/diff_pos_menus/cli.py`), and Web UI (`src/diff_pos_menus/app.py`).
  - Automated test suite (`pytest`) covering normalization, parser column exclusions, comparator modes, Excel reporting, and CLI execution.
