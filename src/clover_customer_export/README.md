# Clover Customer Export & Migration Toolkit

Dependency-free Python 3.10+ toolkit for exporting large Clover POS customer lists (100k+ records) and migrating them to another Clover merchant account.

## Features
- **Reusable for any Clover client:** Pass `--merchant-id`, `--token`, and `--region` via CLI flags, `.env`, or interactive prompts.
- **Full field capture:** Expands `addresses`, `emailAddresses`, `phoneNumbers`, and `metadata` (including `businessName`, `note`, `dobYear`, `dobMonth`, `dobDay`).
- **Automatic clean filtering:** Separates out blank card-swipe stubs (`_clean.csv` / `_clean.jsonl`) from the full raw archive (`_raw.jsonl` / `.csv`).
- **80,000-row CSV chunking:** Splits clean CSVs into <=80,000-row files for Clover's native 100k-limit Dashboard importer.
- **Careful, rate-limited API importer:** Clover REST API v3 has no bulk customer-create endpoint (`POST /customers` is 1 customer per call), so `import_customers.py` runs a **3-record test gate** first, then uses bounded concurrency (`--workers 3`, `--rate 10/s`) well within Clover's `5 concurrent / 16 req/s` limits, with full resume support.

---

## Setup
1. Copy `.env.example` (at the repository root or in this folder) to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Fill in `.env` (or pass `--merchant-id` / `--token` on the command line, or enter them when prompted).
   - Required permission on **Source** token: `Customers: Read`
   - Required permission on **Destination** token: `Customers: Write`
3. Optional: install console scripts from the repository root:
   ```powershell
   python -m pip install --no-build-isolation -e .
   ```

---

## 1. Export Customers
Test connection (5 sample records):
```powershell
clover-export -m <SOURCE_MID> --test
# or: python src/clover_customer_export/export_customers.py -m <SOURCE_MID> --test
```

Run the full resumable export (with 80,000-row clean CSV chunks):
```powershell
clover-export -m <SOURCE_MID> --chunk-size 80000
```

Rebuild/re-chunk CSVs from an existing raw JSONL without calling the API:
```powershell
clover-export -m <SOURCE_MID> --output-dir output2 --finalize-only --chunk-size 80000
```

---

## 2. Import to Destination Clover Merchant
Preview the first 3 payloads without making any API calls:
```powershell
clover-import -i output2/<SOURCE_MID>_customers_clean.jsonl --dry-run
```

Run a standalone **3-record test import** first:
```powershell
clover-import -i output2/<SOURCE_MID>_customers_clean.jsonl -m <DEST_MID> --test
```

Run the full resumable import (runs 3 test records first and pauses for your `yes` confirmation before continuing):
```powershell
clover-import -i output2/<SOURCE_MID>_customers_clean.jsonl -m <DEST_MID>
```

*(You can also import from a `.csv` file like `output2/<SOURCE_MID>_customers_clean_part_001.csv` if needed.)*
