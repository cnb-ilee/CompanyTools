# Session handoff

Read this first in every new session; rewrite it at the end of a session when asked for a handoff.

Last updated: 2026-12-06

## Goal right now

Maintain and extend the KwickPOS Menu Diff Engine (`src/diff_pos_menus/`) — a CLI, Python package, and Streamlit web UI for comparing two KwickPOS `.xlsx` exports.
Standing constraints: never commit `.xlsx`/`.xls` files (excluded via `.gitignore`), keep application code under `src/diff_pos_menus/`, and confirm `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` pass before committing.
Architecture and completed roadmap: [docs/architecture.md](docs/architecture.md); agent rules: [AGENTS.md](AGENTS.md).

## Where things stand

- Branch: `main` (remote `origin`: `https://github.com/cnb-ilee/Diff_POS_Menus.git`).
- Done: Phases 1–5 in [docs/architecture.md](docs/architecture.md) are complete (latest commit `608291d`). `AGENTS.md` and `HANDOFF.md` are set up for cross-agent session handoffs.
- Checks: `.venv\Scripts\pytest` (11 passed) and `.venv\Scripts\ruff check .` (all checks passed) on 2026-12-06.

## Next steps

1. Review and commit the handoff bootstrap changes ([AGENTS.md](AGENTS.md) and [HANDOFF.md](HANDOFF.md)) to `main` once approved.
2. Pick up the next user-requested feature, bug fix, or menu audit task using [AGENTS.md](AGENTS.md) and [.agents/skills/kwickpos-menu-diff/SKILL.md](.agents/skills/kwickpos-menu-diff/SKILL.md).

## Open questions

- Confirm whether to commit and push the `AGENTS.md` and `HANDOFF.md` handoff bootstrap changes to `origin/main`.

## Gotchas

- Windows environment with Python 3.14 in `.venv`: always invoke `.venv\Scripts\pytest`, `.venv\Scripts\ruff`, `.venv\Scripts\streamlit`, and `.venv\Scripts\diff-pos-menus` rather than global binaries.
- `KwickPOS-ID` is excluded by default and `compare_mode="common_columns"` is the default in `src/diff_pos_menus/engine/comparator.py` to avoid false positives from schema drift or blank baseline IDs.
