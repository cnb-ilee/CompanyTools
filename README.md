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
│   ├── parsers/        # Ingestion and normalization for KwickPOS exports
│   ├── engine/         # Core delta comparison & matching logic
│   ├── reporters/      # Excel formatting (openpyxl) and export generators
│   └── utils/          # Data sanitization, currency parsing, string matching
├── tests/              # Pytest test suite with mock menu datasets
├── app.py              # Interactive Streamlit Web UI
├── cli.py              # Command-line entry point
├── Agent.md            # Technical architecture, detailed roadmap, and engineering notes
├── requirements.txt    # Project dependencies
└── README.md           # Project documentation
```

For an in-depth breakdown of the engineering design and phased roadmap, refer to [Agent.md](file:///c:/Users/SALES/OneDrive/Documents/Diff_POS_Menus/Agent.md).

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
python cli.py --original "menu_v1.xlsx" --updated "menu_v2.xlsx" --output "menu_diff_report.xlsx"
```

#### Interactive Web UI
```bash
streamlit run app.py
```
Open your browser to `http://localhost:8501` to drag-and-drop your Excel files and view visual comparison tables.

---

## 📋 Development Roadmap

- [ ] **Phase 1: Ingestion & Schema Discovery** - Parsing KwickPOS export structure and normalization.
- [ ] **Phase 2: Diff Engine Core Logic** - Fast item & modifier matching and delta computation.
- [ ] **Phase 3: Excel Reporter** - Styled, multi-sheet color-coded Excel report generation.
- [ ] **Phase 4: Web UI** - Streamlit drag-and-drop comparison app.
- [ ] **Phase 5: Packaging & Testing** - CI/CD pipeline, edge-case testing, and documentation.

---

## 📄 License
This project is licensed under the MIT License.

