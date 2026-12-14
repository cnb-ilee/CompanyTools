# CompanyTools — Agent Instructions

A private collection of small, relatively simple company programs and scripts for POS merchant operations. Each tool is its own package under `src/`:

- `src/diff_pos_menus/` — KwickPOS menu diff engine (CLI + Streamlit web UI) producing color-coded Excel audits. Architecture: [docs/architecture.md](docs/architecture.md).
- `src/kwickpos_image_downloader/` — KwickPOS image downloader GUI/CLI, released as a Windows `.exe`.
- `src/clover_customer_export/` — Clover REST API customer export/import toolkit.

AI skills are kept in the separate CompanyAISkills repository, not here.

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
- **Libraries:** `pandas`, `openpyxl`, `pydantic`, `streamlit`, `requests`, `tkinter`; dev: `pytest`, `ruff`; build: `PyInstaller`
- **Package Manager:** `pip` inside `.venv`

## Standard Commands
- **Install:** `.venv\Scripts\pip install -e ".[dev]"` (add `[build]` for PyInstaller)
- **Test:** `.venv\Scripts\pytest`
- **Lint:** `.venv\Scripts\ruff check .`
- **Diff POS Menus:** `.venv\Scripts\diff-pos-menus Diff1.xlsx Diff2.xlsx -o menu_diff_report.xlsx`; web UI: `.venv\Scripts\streamlit run src/diff_pos_menus/app.py`
- **KwickPOS GUI / CLI:** `.venv\Scripts\kwickpos-gui`; `.venv\Scripts\kwickpos-download <store_name> [start] [end] [--menu <file>]`
- **Build KwickPOS `.exe`:** `.venv\Scripts\python -m PyInstaller --noconfirm --onefile --windowed --paths src/kwickpos_image_downloader --name KwickPOSImageDownloader src/kwickpos_image_downloader/kwickpos_gui.py`
- **Clover export / import:** `.venv\Scripts\clover-export -m <MERCHANT_ID> --test`; `.venv\Scripts\clover-import -i <FILE> --dry-run`
- **Syntax check (PowerShell):** pass explicit paths to `python -m py_compile`

## Project Structure
- `src/<tool_name>/` — One self-contained package per tool, with `__main__.py` and `version.py`
- `tests/` — Test suite for all tools (`test_<area>.py`; pytest also runs the `unittest` tests)
- `docs/` — Architecture notes and technical references
- `.github/workflows/` — KwickPOS `.exe` release workflow
- `.agents/rules/` — Workspace-level agent guardrails; `.agents/skills/kwickpos-menu-diff/` — companion skill for the diff tool

## Domain Notes (Diff POS Menus)
- **Schema-resilient ingestion:** Default `compare_mode="common_columns"` so a new column in one export doesn't flag every row as modified.
- **KwickPOS-ID exclusion:** Excluded by default because baseline exports may have blank IDs.
- **Identity resolution:** Rows match on sheet-specific composite keys (e.g. `["Item Name", "Category"]` for `Items`).

## Guardrails & Conventions
1. **Script Header Standard:** Every script must start with a header docstring explaining what it does, its requirements, and how to configure/run it.
2. **One package per tool:** Keep each tool under `src/<tool_name>/`; keep reusable logic (parsers, clients, engines) separate from GUI/CLI entrypoints.
3. **Catalog in README:** When adding or changing a tool, update the Tools table and section in `README.md`.
4. **Never commit data, secrets or build artifacts:** `.env`, tokens, `.xlsx`/`.xls`/`.csv`/`.jsonl` exports (they can hold customer PII), `dist/`, `build/`, `*.exe`, `*.spec`, `*_Images/` stay untracked via `.gitignore`.
5. **Independent versioning:** Each tool keeps its own semantic version in `src/<tool_name>/version.py` (or `__init__.py` for `diff_pos_menus`); update `README.md` when bumping. Bumping `src/kwickpos_image_downloader/version.py` on `main` triggers the release workflow.
6. **Required checks before committing:** `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` pass with zero errors.

## Version Control
- Default branch: `main`
- `origin` = personal dev repo (`ilsun-lee/CompanyTools`); everyday commits use the personal identity (global `user.name`/`user.email`).
- `company` = company release repo (`cnb-ilee/CompanyTools`); it only receives release snapshot commits authored with the company identity, made by `promote.ps1` in the release-check skill. Never `git push company main` — the pre-push guard blocks personal commits there.
- Keep commits focused and verify tests/checks before committing.
