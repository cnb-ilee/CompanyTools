# Diff POS Menus — Agent Instructions

Automated diff and audit engine for comparing two KwickPOS menu export spreadsheets (`.xlsx`) across categories, items, modifiers, and pricing, with color-coded Excel audit reports, a CLI, and an interactive Streamlit web UI.

For full architectural diagrams, schema notes, and the phased implementation roadmap, see [docs/architecture.md](docs/architecture.md).

## Tech Stack
- **Language / Runtime:** Python 3.10+ (project `.venv` uses Python 3.14 on Windows)
- **Frameworks & Libraries:** `pandas`, `openpyxl`, `pydantic`, `streamlit`, `pytest`, `ruff`
- **Package Manager:** `pip` inside `.venv`

## Standard Commands
- **Install:** `.venv\Scripts\pip install -r requirements.txt`
- **Dev / Run Web UI:** `.venv\Scripts\streamlit run src/app.py`
- **Run CLI:** `.venv\Scripts\python -m src.cli Diff1.xlsx Diff2.xlsx -o menu_diff_report.xlsx`
- **Test:** `.venv\Scripts\pytest`
- **Lint / Format:** `.venv\Scripts\ruff check .`

## Project Structure
- `src/` — Core application source code and entrypoints:
  - `src/app.py` — Interactive Streamlit web UI (`streamlit run src/app.py`)
  - `src/cli.py` — Command-line interface (`python -m src.cli` or `python src/cli.py`)
  - `src/parsers/kwickpos_parser.py` — Multi-sheet Excel ingestion, blank cleanup, `KwickPOS-ID` exclusion, primary-key resolution
  - `src/engine/models.py` — Pydantic domain models (`MenuDiffResult`, `SheetDiff`, `RowDiff`, `FieldDiff`, `DiffStatus`)
  - `src/engine/comparator.py` — $O(N + M)$ hash-indexed comparison engine and schema-drift handling (`common_columns` vs `all_columns`)
  - `src/reporters/excel_reporter.py` — Styled multi-sheet Excel report generator (`openpyxl`)
  - `src/utils/normalizer.py` — Empty-cell, numeric/currency, and string normalization
- `tests/` — Pytest unit and integration suite (`test_normalizer.py`, `test_parser.py`, `test_comparator.py`)
- `docs/` — Architecture notes, specs, and roadmap ([docs/architecture.md](docs/architecture.md))
- `.agents/` — Workspace-level agent rules (`rules/`) and skills (`skills/`)

## Architecture & Domain Context
- **Schema-Resilient Ingestion:** POS exports may differ in column sets (e.g., `Diff2.xlsx` adds `Cost` and `Vendor Name`). Default `compare_mode="common_columns"` isolates item-level deltas without flagging every row as modified when a new column appears.
- **KwickPOS-ID Exclusion:** `KwickPOS-ID` is excluded by default because baseline exports may have blank IDs while updated exports have populated integers, which would otherwise trigger false modifications across matching items.
- **Identity Resolution:** Rows are matched by sheet-specific composite primary keys (e.g., `["Item Name", "Category"]` for `Items`, `["Group Name", "Modifier Name"]` for `Global Modifiers`).
- **Decoupled Output:** Diff models in `src/engine/models.py` are independent of presentation layers (`src/app.py`, `src/cli.py`, `src/reporters/excel_reporter.py`).

## Guardrails & Conventions
- **Never commit spreadsheets:** `.xlsx` and `.xls` files (including `Diff1.xlsx`, `Diff2.xlsx`, and generated audit reports) must remain excluded via `.gitignore`.
- **Keep source under `src/`:** Place application modules and entrypoints (`src/app.py`, `src/cli.py`) under `src/` and run via `streamlit run src/app.py` or `python -m src.cli`.
- **Required checks before committing:** Run `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` and confirm both pass with zero errors.
- **Educational comments:** Keep detailed, clear comments in Python/Streamlit files explaining non-obvious behavior.

## Version Control
- Default branch: `main` (`origin`: `https://github.com/cnb-ilee/Diff_POS_Menus.git`)
- Keep commits focused and verify tests/checks before committing.
