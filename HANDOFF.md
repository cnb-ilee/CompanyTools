# Session handoff

Read this first in every new session; rewrite it at the end of a session when asked for a handoff.

Last updated: 2026-12-13

## Goal right now

Maintain CompanyTools — the collection of small company programs and scripts under `src/` (Diff POS Menus, KwickPOS Image Downloader, Clover Customer Export).
Standing constraints: never commit spreadsheets/CSV exports, `.env`, tokens or build artifacts; one package per tool under `src/`; confirm `.venv\Scripts\pytest` and `.venv\Scripts\ruff check .` pass before committing. See [AGENTS.md](AGENTS.md).

## Where things stand

- Branch: `main`. Repo renamed from `Diff_POS_Menus` to `CompanyTools` (folder and both GitHub repos) on 2026-12-13.
- `kwickpos_image_downloader` and `clover_customer_export` (code, tests, docs, release workflow) were copied in from CompanyAISkills as a fresh copy; their earlier history stays in CompanyAISkills.
- Earlier KwickPOS `.exe` releases (`kwickpos-image-downloader-v1.0.0`, `v1.0.1`) remain on the CompanyAISkills GitHub repo; new releases will be published here.

## Next steps

1. Pick up the next user-requested feature, fix, or new small tool (see "Adding a new tool" in [README.md](README.md)).

## Open questions

None.

## Gotchas

- Windows with Python 3.14 in `.venv`: invoke `.venv\Scripts\pytest`, `.venv\Scripts\ruff`, `.venv\Scripts\streamlit` etc. rather than global binaries.
- Diff POS Menus excludes `KwickPOS-ID` and uses `compare_mode="common_columns"` by default to avoid false positives.
- The KwickPOS release workflow only runs when `src/kwickpos_image_downloader/version.py` changes on `main`, and skips if the release tag already exists.
