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

### 2.2 Recommended Tech Stack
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

### Key Data Normalization Points:
- **Price Normalization:** Strip currency symbols (`$`, `USD`), parse string decimals into exact `Decimal` or float types to avoid precision loss.
- **Text Canonicalization:** Trim leading/trailing whitespace, normalize Unicode quotation marks, and support case-insensitive key lookups while preserving original display names.
- **Identity Resolution:** Support composite primary keys when unique item IDs are absent (e.g., `(Category, Item Name)` or `(SKU, Item Name)`).

---

## 4. Phased Implementation Roadmap

### Phase 1: Ingestion & Schema Discovery
- **Objectives:**
  - Inspect sample KwickPOS exports to establish exact sheet names, column headers, and data formats.
  - Build the parser module (`src/parsers/kwickpos_parser.py`) to extract clean dataframes for items, categories, and modifiers.
- **Deliverables:**
  - Standardized internal schema representation.
  - File loader capable of auto-detecting sheet structure and validating required headers.
- **Acceptance Criteria:**
  - Successfully parse sample exports into normalized data models with zero unhandled exceptions.

### Phase 2: Diff Engine Core Logic
- **Objectives:**
  - Develop the comparison engine (`src/engine/comparator.py`).
  - Implement two-way comparison logic:
    - **Added:** Entities present in File B but not File A.
    - **Removed:** Entities present in File A but not File B.
    - **Modified:** Entities present in both but possessing different attributes (e.g., Price, Tax, Printer, Modifier rules).
- **Deliverables:**
  - Delta calculation algorithms for items, prices, and nested modifier groups.
  - Unit tests covering addition, deletion, and partial modification scenarios.
- **Acceptance Criteria:**
  - 100% test coverage over synthetic edge cases (e.g., duplicate names, float precision differences, missing fields).

### Phase 3: Reporting & Excel Export Generator
- **Objectives:**
  - Build `src/reporters/excel_reporter.py` to produce a high-fidelity audit workbook.
  - Style rules:
    - 🟩 **Green:** Newly added items or modifiers.
    - 🟥 **Red:** Removed items or modifiers.
    - 🟨 **Yellow:** Modified fields (side-by-side: `Old Value -> New Value`).
  - Generate an executive **Summary Dashboard** sheet showing count metrics (total changes, price delta summary).
- **Deliverables:**
  - Formatted `.xlsx` report ready for restaurant managers and POS technicians.
- **Acceptance Criteria:**
  - The generated Excel spreadsheet opens cleanly in Microsoft Excel, Google Sheets, and LibreOffice with intuitive color coding.

### Phase 4: Interactive Web Interface (Streamlit)
- **Objectives:**
  - Build an easy-to-use GUI for non-technical users (`app.py`).
  - Features:
    - Dual drag-and-drop file uploaders ("Original Menu" vs "New Menu").
    - Filterable data tables (e.g., filter by category, show only price increases, show removed items).
    - One-click download button for the generated Excel diff report.
- **Deliverables:**
  - Self-contained Streamlit application.
- **Acceptance Criteria:**
  - End-to-end workflow executable from browser in under 5 seconds for standard menu sizes (< 5,000 items).

### Phase 5: Packaging, CI/CD & Deployment
- **Objectives:**
  - Package project with clear entry points (CLI command + Web UI command).
  - Setup GitHub Actions for automated linting and testing.
  - Prepare executable instructions or Docker container for offline/local restaurant deployment.

---

## 5. Prerequisites & Dependencies

### System Requirements:
- Python 3.10, 3.11, or 3.12
- Git

### Recommended Libraries:
```text
pandas>=2.0.0
openpyxl>=3.1.0
pydantic>=2.0.0
streamlit>=1.30.0
pytest>=8.0.0
ruff>=0.4.0
```

### Required Inputs from User:
1. **Sample KwickPOS Export Files:** 1–2 real or sanitized export files to verify column naming and sheet structures.
2. **Key Matching Preference:** Clarify if Item Name is strictly unique, or if SKU/Barcode or Category + Item Name should define identity.
