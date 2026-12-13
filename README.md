# CompanyTools

A private collection of small, relatively simple company programs and scripts for POS merchant operations. Each tool lives in its own package under `src/` and installs its own console commands.

> **Script Header Standard**: Every script in this repository must include a detailed header comment block at the very top explaining what the script does, its dependencies/requirements, and how to configure and run it.

AI skills live in the separate **CompanyAISkills** repository.

---

## 🧰 Tools

| Tool | Version | Commands | Description |
| :--- | :--- | :--- | :--- |
| [Diff POS Menus](#diff-pos-menus) ([`src/diff_pos_menus/`](./src/diff_pos_menus/)) | `0.1.0` | `diff-pos-menus` | Compares two KwickPOS menu export spreadsheets and produces a color-coded Excel audit of added, removed and changed items, modifiers and prices. Also has a Streamlit web UI. |
| [KwickPOS Image Downloader](#kwickpos-image-downloader) ([`src/kwickpos_image_downloader/`](./src/kwickpos_image_downloader/)) | `1.0.1` | `kwickpos-gui`, `kwickpos-download`, `kwickpos-rename` | Desktop GUI and CLI for downloading KwickPOS / KwickMenu item images and renaming them from a menu export. Ships as a standalone Windows `.exe`. |
| [Clover Customer Export](#clover-customer-export) ([`src/clover_customer_export/`](./src/clover_customer_export/)) | `1.0.0` | `clover-export`, `clover-import` | Resumable, rate-limited export and import of large (100k+) Clover customer lists through the Clover REST API. |

---

## 🚀 Getting Started

```powershell
# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# Install all tools, console commands and dev dependencies (editable)
pip install -e ".[dev]"

# Run unit tests & linter
pytest -v
ruff check .
```

Copy `.env.example` to `.env` and fill in only the values the tool you run needs. Never commit `.env`.

---

## Diff POS Menus

An automated diff and audit engine that compares two **KwickPOS** menu export spreadsheets across categories, items, modifiers and prices (including additions, removals, price adjustments and kitchen printer routing).

- **Field-level diffing:** Item names, prices, tax categories, kitchen printer routing and modifier groups.
- **Color-coded Excel output:** 🟩 added, 🟥 removed, 🟨 modified (`Old ➔ New`), plus an executive summary sheet.
- **Interfaces:** `diff-pos-menus` console command, `python -m diff_pos_menus`, or the Streamlit web UI.

```powershell
# Compare two menus (KwickPOS-ID excluded by default)
diff-pos-menus Diff1.xlsx Diff2.xlsx -o menu_diff_report.xlsx

# Include KwickPOS-ID / flag all column mismatches across different schemas
diff-pos-menus Diff1.xlsx Diff2.xlsx --include-id -o menu_diff_report.xlsx
diff-pos-menus Diff1.xlsx Diff2.xlsx --compare-mode all_columns

# Interactive web UI (http://localhost:8501)
streamlit run src/diff_pos_menus/app.py
```

Architecture and roadmap: [docs/architecture.md](docs/architecture.md). A companion agent skill is at [`.agents/skills/kwickpos-menu-diff/SKILL.md`](.agents/skills/kwickpos-menu-diff/SKILL.md).

## KwickPOS Image Downloader

| File | Description |
| :--- | :--- |
| [`kwickpos_gui.py`](./src/kwickpos_image_downloader/kwickpos_gui.py) | Desktop GUI (and `.exe` entrypoint) for downloading KwickPOS / KwickMenu images with customer name, range (default 1–200), and optional Excel/CSV menu file. Rejects placeholder images under 50 bytes and stops after 10 consecutive missing/invalid images. |
| [`kwickpos_downloader.py`](./src/kwickpos_image_downloader/kwickpos_downloader.py) | Reusable downloader engine with placeholder filtering, rate-limit protection, and progress/cancellation callbacks. |
| [`kwickpos_menu.py`](./src/kwickpos_image_downloader/kwickpos_menu.py) | Parser for KwickPOS `.csv`/`.xlsx` menu exports that extracts `Category Name` and `Item Name` from the Items table and sanitizes filenames. |
| [`DownloadImage.py`](./src/kwickpos_image_downloader/DownloadImage.py) | CLI wrapper for downloading images from the terminal. |
| [`RenameImages.py`](./src/kwickpos_image_downloader/RenameImages.py) | Renames downloaded `<ID>.jpg` images to `<Category>_<ItemName>.jpg` using a menu export. |

```powershell
kwickpos-gui                                   # or: python -m kwickpos_image_downloader
kwickpos-download <store_name> [start] [end] [--menu <file>]

# Build the standalone Windows .exe (outputs to dist/KwickPOSImageDownloader.exe)
pip install -e ".[build]"
python -m PyInstaller --noconfirm --onefile --windowed --paths src/kwickpos_image_downloader --name KwickPOSImageDownloader src/kwickpos_image_downloader/kwickpos_gui.py
```

Bumping `src/kwickpos_image_downloader/version.py` on `main` triggers [`.github/workflows/release-kwickpos-image-downloader.yml`](.github/workflows/release-kwickpos-image-downloader.yml), which builds the `.exe` and publishes it to GitHub Releases.

## Clover Customer Export

| File | Description |
| :--- | :--- |
| [`clover_client.py`](./src/clover_customer_export/clover_client.py) | Dependency-free Clover REST API v3 client, `.env` loader, and exponential-backoff retry utilities. |
| [`export_customers.py`](./src/clover_customer_export/export_customers.py) | Resumable customer exporter for 100k+ records with filtering and 80k-row CSV chunking. |
| [`import_customers.py`](./src/clover_customer_export/import_customers.py) | Resumable, rate-limited customer importer with a mandatory 3-record test gate and bounded concurrency. |

```powershell
clover-export -m <MERCHANT_ID> --test
clover-import -i <FILE> --dry-run
```

Details: [src/clover_customer_export/README.md](src/clover_customer_export/README.md) and [docs/clover_customer_export_conversation_notes.md](docs/clover_customer_export_conversation_notes.md).

---

## 🏗️ Project Structure

```text
CompanyTools/
├── src/
│   ├── diff_pos_menus/                 # KwickPOS menu diff engine, CLI & Streamlit UI
│   ├── kwickpos_image_downloader/      # KwickPOS image downloader GUI/CLI
│   └── clover_customer_export/         # Clover customer export/import toolkit
├── tests/                              # Pytest/unittest suite for all tools
├── docs/                               # Architecture notes & technical references
├── .github/workflows/                  # KwickPOS .exe release workflow
├── .agents/
│   ├── rules/                          # Workspace-level agent guardrails
│   └── skills/                         # kwickpos-menu-diff companion skill
├── AGENTS.md                           # Cross-agent instructions, commands & guardrails
├── HANDOFF.md                          # Session handoff notes
├── pyproject.toml                      # Packaging, dependencies, console scripts, pytest & ruff config
├── .env.example                        # Template environment variables
└── README.md
```

## Adding a new tool

1. Create `src/<tool_name>/` with `__init__.py`, `__main__.py`, `version.py` (`__version__`), and a header docstring in every script.
2. Register its console commands under `[project.scripts]` in `pyproject.toml` and any new dependencies.
3. Add tests under `tests/test_<tool_name>.py`.
4. Add a row to the **Tools** table above and a short section with usage.

---

## 📄 License
This project is licensed under the MIT License.
