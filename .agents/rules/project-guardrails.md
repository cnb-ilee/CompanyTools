# Project Guardrails: Diff POS Menus

- Never commit `.xlsx` or `.xls` spreadsheet files (including sample POS exports and generated diff reports). Verify `.gitignore` keeps them untracked.
- Always run `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` before committing changes.
- Keep application source code and entrypoints (`app.py`, `cli.py`, `__main__.py`) under `src/diff_pos_menus/` and run via `streamlit run src/diff_pos_menus/app.py`, `diff-pos-menus`, or `python -m diff_pos_menus`.
- Default `KwickPOS-ID` exclusion to `True` and `compare_mode` to `"common_columns"` unless explicitly requested otherwise.
