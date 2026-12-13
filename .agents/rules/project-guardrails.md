# Project Guardrails: CompanyTools

- Never commit spreadsheets or data exports (`.xlsx`, `.xls`, `.csv`, `.jsonl`), including sample POS exports, diff reports and Clover customer exports. Verify `.gitignore` keeps them untracked.
- Never commit `.env`, API tokens, build outputs (`dist/`, `build/`, `*.exe`, `*.spec`) or downloaded media (`*_Images/`).
- Always run `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` before committing changes.
- Keep each tool in its own package under `src/<tool_name>/` with its own entrypoints and version; update the Tools table in `README.md` when adding or changing one.
- Diff POS Menus: default `KwickPOS-ID` exclusion to `True` and `compare_mode` to `"common_columns"` unless explicitly requested otherwise.
- Every script starts with a header docstring explaining purpose, requirements, configuration and usage.
