"""Resumable Clover POS customer exporter for large merchant lists (100k+ customers).

Outputs:
  - <output_dir>/<mId>_customers_raw.jsonl   (full nested JSON records, appended per page)
  - <output_dir>/<mId>_customers.csv         (deduplicated UTF-8 BOM CSV for Excel/CRM)
  - <output_dir>/<mId>_customers_part_XXX.csv (optional, if --chunk-size is set)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

try:
    from .clover_client import (
        CloverAPIError,
        CloverClient,
        load_dotenv,
        resolve_base_url,
        resolve_credential,
    )
    from .version import __version__
except ImportError:
    from clover_client import (
        CloverAPIError,
        CloverClient,
        load_dotenv,
        resolve_base_url,
        resolve_credential,
    )
    from version import __version__

CSV_COLUMNS = [
    "id",
    "firstName",
    "lastName",
    "businessName",
    "email",
    "allEmails",
    "phone",
    "allPhones",
    "address1",
    "address2",
    "address3",
    "city",
    "state",
    "zip",
    "country",
    "marketingAllowed",
    "customerSinceMs",
    "customerSinceIso",
    "dobYear",
    "dobMonth",
    "dobDay",
    "note",
    "allAddressesJson",
]


def _extract_elements(container: Any) -> list[dict[str, Any]]:
    """Handle Clover's {'elements': [...]} wrapper or a plain list."""
    if isinstance(container, dict):
        elems = container.get("elements")
        return elems if isinstance(elems, list) else []
    if isinstance(container, list):
        return container
    return []


def _epoch_ms_to_iso(epoch_ms: Any) -> str:
    if epoch_ms is None or epoch_ms == "":
        return ""
    try:
        ts = int(epoch_ms) / 1000.0
        return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError, OSError):
        return ""


def flatten_customer(cust: dict[str, Any]) -> dict[str, Any]:
    """Flatten a Clover customer JSON record into a clean CSV row dict."""
    emails = [
        e.get("emailAddress", "").strip()
        for e in _extract_elements(cust.get("emailAddresses"))
        if isinstance(e, dict) and e.get("emailAddress")
    ]
    phones = [
        p.get("phoneNumber", "").strip()
        for p in _extract_elements(cust.get("phoneNumbers"))
        if isinstance(p, dict) and p.get("phoneNumber")
    ]
    addresses = [
        a for a in _extract_elements(cust.get("addresses")) if isinstance(a, dict)
    ]
    primary_addr = addresses[0] if addresses else {}

    metadata = cust.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}

    since_ms = cust.get("customerSince", "")

    return {
        "id": cust.get("id", ""),
        "firstName": cust.get("firstName", "") or "",
        "lastName": cust.get("lastName", "") or "",
        "businessName": metadata.get("businessName", "") or "",
        "email": emails[0] if emails else "",
        "allEmails": "; ".join(emails),
        "phone": phones[0] if phones else "",
        "allPhones": "; ".join(phones),
        "address1": primary_addr.get("address1", "") or "",
        "address2": primary_addr.get("address2", "") or "",
        "address3": primary_addr.get("address3", "") or "",
        "city": primary_addr.get("city", "") or "",
        "state": primary_addr.get("state", "") or "",
        "zip": primary_addr.get("zip", "") or "",
        "country": primary_addr.get("country", "") or "",
        "marketingAllowed": cust.get("marketingAllowed", ""),
        "customerSinceMs": since_ms,
        "customerSinceIso": _epoch_ms_to_iso(since_ms),
        "dobYear": metadata.get("dobYear", "") or "",
        "dobMonth": metadata.get("dobMonth", "") or "",
        "dobDay": metadata.get("dobDay", "") or "",
        "note": metadata.get("note", "") or "",
        "allAddressesJson": json.dumps(addresses, ensure_ascii=False) if len(addresses) > 1 else "",
    }


def load_checkpoint(path: Path) -> dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"next_offset": 0, "pages_fetched": 0, "raw_records": 0, "completed": False}


def save_checkpoint(path: Path, state: dict[str, Any]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(path)


def has_customer_info(cust: dict[str, Any]) -> bool:
    """Return True if the customer has any name, email, phone, address, or metadata (not a blank card-swipe stub)."""
    if (cust.get("firstName") or "").strip() or (cust.get("lastName") or "").strip():
        return True
    if _extract_elements(cust.get("emailAddresses")):
        return True
    if _extract_elements(cust.get("phoneNumbers")):
        return True
    if _extract_elements(cust.get("addresses")):
        return True
    meta = cust.get("metadata")
    return isinstance(meta, dict) and any(v not in (None, "") for v in meta.values())


def finalize_csv(
    raw_jsonl_path: Path,
    csv_path: Path,
    *,
    chunk_size: int = 0,
) -> tuple[int, int, int]:
    """Read raw JSONL, deduplicate by customer id, and write full + clean UTF-8 BOM CSVs (plus optional chunks)."""
    if not raw_jsonl_path.is_file():
        raise FileNotFoundError(f"Raw export file not found: {raw_jsonl_path}")

    seen_ids: set[str] = set()
    rows: list[dict[str, Any]] = []
    clean_rows: list[dict[str, Any]] = []
    clean_raw_records: list[dict[str, Any]] = []
    raw_count = 0

    with raw_jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw_count += 1
            cust = json.loads(line)
            cid = str(cust.get("id", "")).strip()
            if cid:
                if cid in seen_ids:
                    continue
                seen_ids.add(cid)
            flat = flatten_customer(cust)
            rows.append(flat)
            if has_customer_info(cust):
                clean_rows.append(flat)
                clean_raw_records.append(cust)

    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    clean_csv_path = csv_path.with_name(f"{csv_path.stem}_clean.csv")
    with clean_csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(clean_rows)

    clean_jsonl_path = csv_path.with_name(f"{csv_path.stem}_clean.jsonl")
    with clean_jsonl_path.open("w", encoding="utf-8") as f:
        for cust in clean_raw_records:
            f.write(json.dumps(cust, ensure_ascii=False) + "\n")

    if chunk_size and chunk_size > 0 and clean_rows:
        stem = clean_csv_path.stem
        parent = csv_path.parent
        total_parts = (len(clean_rows) + chunk_size - 1) // chunk_size
        for idx in range(total_parts):
            part_rows = clean_rows[idx * chunk_size : (idx + 1) * chunk_size]
            part_path = parent / f"{stem}_part_{idx + 1:03d}.csv"
            with part_path.open("w", encoding="utf-8-sig", newline="") as pf:
                writer = csv.DictWriter(pf, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                writer.writerows(part_rows)
        print(f"Wrote {total_parts} chunked clean CSV file(s) ({chunk_size} rows/file max).")

    return raw_count, len(rows), len(clean_rows)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export Clover POS customers via REST API v3 with resume, backoff, and deduplication."
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-m", "--merchant-id", help="Source Clover Merchant ID (e.g. <SOURCE_MID>)")
    parser.add_argument("-t", "--token", help="Source Clover API Token (Customers: Read)")
    parser.add_argument(
        "-r", "--region",
        choices=["us", "ca", "eu", "la", "sandbox"],
        help="Clover region shortcut (default: us)",
    )
    parser.add_argument("--base-url", help="Override Clover API base URL directly")
    parser.add_argument("-o", "--output-dir", default="output", help="Output directory (default: output)")
    parser.add_argument("--limit", type=int, default=1000, help="Records per API page (1-1000, default: 1000)")
    parser.add_argument(
        "--expand",
        default="addresses,emailAddresses,phoneNumbers,metadata",
        help="Comma-separated Clover expand fields (default: addresses,emailAddresses,phoneNumbers,metadata)",
    )
    parser.add_argument("--delay", type=float, default=0.15, help="Minimum delay in seconds between requests")
    parser.add_argument("--max-pages", type=int, default=0, help="Stop after N pages (0 = unlimited)")
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=0,
        help="Optional max rows per split CSV file (e.g. 1500 for third-party CSV uploaders)",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Connection test: fetch 5 customers, print a preview, and exit without modifying checkpoints",
    )
    parser.add_argument("--reset", action="store_true", help="Ignore existing checkpoint and start fresh")
    parser.add_argument(
        "--finalize-only",
        action="store_true",
        help="Skip API calls and rebuild deduplicated CSV(s) from existing raw JSONL",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = parse_args(argv)

    limit = max(1, min(args.limit, 1000))
    merchant_id = resolve_credential(
        args.merchant_id,
        "CLOVER_SOURCE_MID",
        "Source Clover Merchant ID (mId)",
    )

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_jsonl_path = out_dir / f"{merchant_id}_customers_raw.jsonl"
    csv_path = out_dir / f"{merchant_id}_customers.csv"
    checkpoint_path = out_dir / f"{merchant_id}_export_checkpoint.json"

    if args.finalize_only:
        raw_count, unique_count, clean_count = finalize_csv(raw_jsonl_path, csv_path, chunk_size=args.chunk_size)
        print(
            f"Finalized {unique_count:,} unique customers ({clean_count:,} with contact/name/meta info) "
            f"from {raw_count:,} raw records -> {csv_path}"
        )
        return 0

    api_token = resolve_credential(
        args.token,
        "CLOVER_SOURCE_TOKEN",
        "Source Clover API Token",
        secret=True,
    )
    base_url = resolve_base_url(args.region, args.base_url)

    client = CloverClient(
        merchant_id=merchant_id,
        api_token=api_token,
        base_url=base_url,
        min_delay=args.delay,
    )

    if args.test:
        print(f"Testing connection to {base_url} for merchant {merchant_id}...")
        try:
            resp = client.get_customers_page(limit=5, offset=0, expand=args.expand)
        except CloverAPIError as err:
            print(f"API Error: {err}\n{err.body}", file=sys.stderr)
            return 1
        elements = _extract_elements(resp)
        print(f"Success! Received {len(elements)} sample customer(s).")
        for idx, cust in enumerate(elements, 1):
            flat = flatten_customer(cust)
            print(
                f"  {idx}. [{flat['id']}] {flat['firstName']} {flat['lastName']} "
                f"| email={flat['email']} | phone={flat['phone']} | biz={flat['businessName']}"
            )
        return 0

    if args.reset:
        for p in (raw_jsonl_path, checkpoint_path):
            if p.exists():
                p.unlink()
        print("Reset previous export state.")

    state = load_checkpoint(checkpoint_path)
    if state.get("completed"):
        print(
            f"Export for {merchant_id} already marked completed "
            f"({state.get('raw_records', 0):,} raw records). Use --reset to re-export or --finalize-only to rebuild CSV."
        )
        raw_count, unique_count, clean_count = finalize_csv(raw_jsonl_path, csv_path, chunk_size=args.chunk_size)
        print(f"CSV up to date: {unique_count:,} unique ({clean_count:,} clean) -> {csv_path}")
        return 0

    offset = int(state.get("next_offset", 0))
    pages_fetched = int(state.get("pages_fetched", 0))
    raw_records = int(state.get("raw_records", 0))
    pages_this_run = 0

    print(
        f"Starting export for merchant {merchant_id} from {base_url} "
        f"(offset={offset:,}, limit={limit})..."
    )

    try:
        with raw_jsonl_path.open("a", encoding="utf-8") as raw_file:
            while True:
                resp = client.get_customers_page(limit=limit, offset=offset, expand=args.expand)
                elements = _extract_elements(resp)

                if not elements:
                    state["completed"] = True
                    save_checkpoint(checkpoint_path, state)
                    print("Reached empty page — export complete.")
                    break

                for cust in elements:
                    raw_file.write(json.dumps(cust, ensure_ascii=False) + "\n")
                raw_file.flush()

                count = len(elements)
                offset += count
                pages_fetched += 1
                pages_this_run += 1
                raw_records += count

                state.update(
                    {
                        "next_offset": offset,
                        "pages_fetched": pages_fetched,
                        "raw_records": raw_records,
                        "completed": count < limit,
                    }
                )
                save_checkpoint(checkpoint_path, state)

                print(f"  Page {pages_fetched}: +{count} records (total raw: {raw_records:,}, next offset: {offset:,})")

                if count < limit:
                    print("Final partial page received — export complete.")
                    break

                if args.max_pages and pages_this_run >= args.max_pages:
                    print(f"Reached --max-pages={args.max_pages}. Run again without --reset to resume.")
                    break

    except KeyboardInterrupt:
        print("\nInterrupted by user. Progress saved — run the same command to resume.")
        return 130
    except CloverAPIError as err:
        print(f"\nAPI Error at offset {offset}: {err}\n{err.body}", file=sys.stderr)
        print("Progress saved — fix the issue and run the same command to resume.", file=sys.stderr)
        return 1

    raw_count, unique_count, clean_count = finalize_csv(raw_jsonl_path, csv_path, chunk_size=args.chunk_size)
    print(
        f"Done! {unique_count:,} unique customers ({clean_count:,} with contact/name/meta info, "
        f"from {raw_count:,} raw records) saved to {csv_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
