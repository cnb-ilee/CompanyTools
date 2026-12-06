# Diff POS Menus — Agent Instructions

Automated diff and audit engine for comparing two KwickPOS menu export spreadsheets (`.xlsx`) across categories, items, modifiers, and pricing, with color-coded Excel audit reports, a CLI, and an interactive Streamlit web UI.

For full architectural diagrams, schema notes, and the phased implementation roadmap, see [docs/architecture.md](docs/architecture.md).

## Session handoff

`HANDOFF.md` carries the state of the work from one session to the next, for any agent.

- At the start of a session, read `HANDOFF.md` before anything else and continue from its
  "Next steps". Open other files only when a step points to them.
- When the user asks for a handoff ("handoff", "update the handoff", "wrap up", or `/handoff`),
  rewrite `HANDOFF.md` in place with the sections Goal right now, Where things stand, Next steps,
  Open questions and Gotchas. Keep it under about 80 lines, link to files rather than copying
  them, drop anything finished, update "Last updated", and never record secrets or one-time codes.

## Tech Stack
- **Language / Runtime:** Python 3.10+ (project `.venv` uses Python 3.14 on Windows)
- **Frameworks & Libraries:** `pandas`, `openpyxl`, `pydantic`, `streamlit`, `pytest`, `ruff`
- **Package Manager:** `pip` inside `.venv`

## Standard Commands
- **Install:** `.venv\Scripts\pip install -e ".[dev]"`
- **Dev / Run Web UI:** `.venv\Scripts\streamlit run src/diff_pos_menus/app.py`
- **Run CLI:** `.venv\Scripts\diff-pos-menus Diff1.xlsx Diff2.xlsx -o menu_diff_report.xlsx` (or `.venv\Scripts\python -m diff_pos_menus ...`)
- **Test:** `.venv\Scripts\pytest`
- **Lint / Format:** `.venv\Scripts\ruff check .`

## Project Structure
- `src/diff_pos_menus/` — Core application package:
  - `src/diff_pos_menus/__main__.py` — Module entrypoint (`python -m diff_pos_menus`)
  - `src/diff_pos_menus/app.py` — Interactive Streamlit web UI (`streamlit run src/diff_pos_menus/app.py`)
  - `src/diff_pos_menus/cli.py` — Command-line interface (`diff-pos-menus` console script)
  - `src/diff_pos_menus/parsers/kwickpos_parser.py` — Multi-sheet Excel ingestion, blank cleanup, `KwickPOS-ID` exclusion, primary-key resolution
  - `src/diff_pos_menus/engine/models.py` — Pydantic domain models (`MenuDiffResult`, `SheetDiff`, `RowDiff`, `FieldDiff`, `DiffStatus`)
  - `src/diff_pos_menus/engine/comparator.py` — $O(N + M)$ hash-indexed comparison engine and schema-drift handling (`common_columns` vs `all_columns`)
  - `src/diff_pos_menus/reporters/excel_reporter.py` — Styled multi-sheet Excel report generator (`openpyxl`)
  - `src/diff_pos_menus/utils/normalizer.py` — Empty-cell, numeric/currency, and string normalization
- `tests/` — Pytest unit and integration suite (`test_normalizer.py`, `test_parser.py`, `test_comparator.py`, `test_cli.py`)
- `docs/` — Architecture notes, specs, and roadmap ([docs/architecture.md](docs/architecture.md))
- `.agents/` — Workspace-level agent rules (`rules/`) and standalone skill (`skills/kwickpos-menu-diff/SKILL.md`)

## Architecture & Domain Context
- **Schema-Resilient Ingestion:** POS exports may differ in column sets (e.g., `Diff2.xlsx` adds `Cost` and `Vendor Name`). Default `compare_mode="common_columns"` isolates item-level deltas without flagging every row as modified when a new column appears.
- **KwickPOS-ID Exclusion:** `KwickPOS-ID` is excluded by default because baseline exports may have blank IDs while updated exports have populated integers, which would otherwise trigger false modifications across matching items.
- **Identity Resolution:** Rows are matched by sheet-specific composite primary keys (e.g., `["Item Name", "Category"]` for `Items`, `["Group Name", "Modifier Name"]` for `Global Modifiers`).
- **Decoupled Output:** Diff models in `src/engine/models.py` are independent of presentation layers (`src/app.py`, `src/cli.py`, `src/reporters/excel_reporter.py`).

## Guardrails & Conventions
- **Never commit spreadsheets:** `.xlsx` and `.xls` files (including `Diff1.xlsx`, `Diff2.xlsx`, and generated audit reports) must remain excluded via `.gitignore`.
- **Keep source under `src/diff_pos_menus/`:** Place application modules and entrypoints (`app.py`, `cli.py`, `__main__.py`) under `src/diff_pos_menus/` and run via `streamlit run src/diff_pos_menus/app.py`, `diff-pos-menus`, or `python -m diff_pos_menus`.
- **Required checks before committing:** Run `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` and confirm both pass with zero errors.
- **Educational comments:** Keep detailed, clear comments in Python/Streamlit files explaining non-obvious behavior.

## Version Control
- Default branch: `main` (`origin`: `https://github.com/cnb-ilee/Diff_POS_Menus.git`)
- Keep commits focused and verify tests/checks before committing.
