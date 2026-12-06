# Diff POS Menus (KwickPOS Comparison Tool)

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An automated diff and audit engine designed to compare two **KwickPOS** menu export spreadsheets and display differences across categories, items, modifiers, and prices (including additions, removals, price adjustments, and kitchen printer routing).

---

## 📌 Features

- **Automated Entity Diffing:** Detects added, removed, and modified items between original and updated menu exports.
- **Field-Level Granularity:** Tracks changes across Item Names, Prices, Tax Categories, Kitchen Printer Routing, and Modifier Groups.
- **Visual Color-Coded Excel Output:**
  - 🟩 **Green:** Newly added items / modifiers
  - 🟥 **Red:** Removed items / modifiers
  - 🟨 **Yellow:** Modified fields with side-by-side (`Old -> New`) tracking
- **Executive Summary Dashboard:** High-level metrics showing total item counts, net price impacts, and category changes.
- **Multiple Interfaces:** Run via command-line interface (CLI) or a lightweight, interactive web UI (Streamlit).

---

## 🏗️ Project Architecture

```
Diff_POS_Menus/
├── src/
│   ├── app.py          # Interactive Streamlit Web UI
│   ├── cli.py          # Command-line entry point
│   ├── parsers/        # Ingestion and normalization for KwickPOS exports
│   ├── engine/         # Core delta comparison & matching logic
│   ├── reporters/      # Excel formatting (openpyxl) and export generators
│   └── utils/          # Data sanitization, currency parsing, string matching
├── tests/              # Pytest test suite with mock menu datasets
├── docs/
│   └── architecture.md # Technical architecture, detailed roadmap, and engineering notes
├── .agents/rules/      # Workspace-level agent guardrails
├── AGENTS.md           # Cross-agent instructions, commands, and guardrails
├── requirements.txt    # Project dependencies
└── README.md           # Project documentation
```

For an in-depth breakdown of the engineering design and phased roadmap, refer to [docs/architecture.md](docs/architecture.md). For AI coding agent instructions and commands, see [AGENTS.md](AGENTS.md).

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10 or higher
- Git

### 2. Installation
Clone the repository and set up a virtual environment:

```bash
git clone https://github.com/cnb-ilee/Diff_POS_Menus.git
cd Diff_POS_Menus

# Create and activate virtual environment
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Usage

#### Command-Line Interface (CLI)
```bash
# Compare two menus (KwickPOS-ID excluded by default)
python -m src.cli Diff1.xlsx Diff2.xlsx -o menu_diff_report.xlsx

# Include KwickPOS-ID in comparison if needed
python -m src.cli Diff1.xlsx Diff2.xlsx --include-id -o menu_diff_report.xlsx

# Flag all column mismatches across different schemas
python -m src.cli Diff1.xlsx Diff2.xlsx --compare-mode all_columns
```

#### Interactive Web UI
```bash
streamlit run src/app.py
```
Open your browser to `http://localhost:8501` to drag-and-drop your Excel files, toggle `Exclude 'KwickPOS-ID'`, filter changes by status, and download color-coded `.xlsx` audit reports.

#### Running Unit Tests
```bash
pytest -v
```

---

## 📋 Development Roadmap

- [x] **Phase 1: Ingestion & Schema Discovery** - Parsing multi-sheet KwickPOS exports with optional KwickPOS-ID exclusion.
- [x] **Phase 2: Diff Engine Core Logic** - Two-way entity matching and field-level delta calculation.
- [x] **Phase 3: Excel Reporter** - Styled, multi-sheet color-coded Excel audit generator (`openpyxl`).
- [x] **Phase 4: Web UI** - Interactive Streamlit comparison dashboard with one-click Excel download.
- [x] **Phase 5: Automated Testing** - 8 unit and integration tests passing across synthetic and real export files.


---

## 📄 License
This project is licensed under the MIT License.

