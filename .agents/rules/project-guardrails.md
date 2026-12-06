# Project Guardrails: Diff POS Menus

- Never commit `.xlsx` or `.xls` spreadsheet files (including sample POS exports and generated diff reports). Verify `.gitignore` keeps them untracked.
- Always run `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` before committing changes.
- Keep application source code and entrypoints (`src/app.py`, `src/cli.py`) under `src/` and run via `streamlit run src/app.py` or `python -m src.cli`.
- Default `KwickPOS-ID` exclusion to `True` and `compare_mode` to `"common_columns"` unless explicitly requested otherwise.
