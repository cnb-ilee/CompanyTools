"""Resumable Clover POS customer importer with 3-record test gate and rate-limited concurrency.

Note: Clover REST API v3 does not provide a bulk customer creation endpoint; each customer
is created via POST /v3/merchants/{mId}/customers. To speed up large migrations safely,
this script supports bounded concurrency (--workers, max 4) and global rate limiting
(--rate, default 10 req/s) well within Clover's 5-concurrent / 16-req-per-sec token limits.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import sys
import threading
import time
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


class GlobalRateLimiter:
    """Thread-safe rate limiter with shared 429 cooldown across all worker threads."""

    def __init__(self, rate_per_sec: float) -> None:
        self._min_interval = (1.0 / rate_per_sec) if rate_per_sec > 0 else 0.0
        self._lock = threading.Lock()
        self._next_allowed = 0.0
        self._pause_until = 0.0

    def acquire(self) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                wait_until = max(self._next_allowed, self._pause_until)
                if now >= wait_until:
                    self._next_allowed = now + self._min_interval
                    return
                sleep_for = wait_until - now
            time.sleep(sleep_for)

    def trigger_cooldown(self, seconds: float) -> None:
        with self._lock:
            target = time.monotonic() + max(seconds, 1.0)
            self._pause_until = max(self._pause_until, target)


def _trunc(val: Any, max_len: int) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    return s[:max_len] if len(s) > max_len else s


def _extract_elements(container: Any) -> list[dict[str, Any]]:
    if isinstance(container, dict):
        elems = container.get("elements")
        return elems if isinstance(elems, list) else []
    if isinstance(container, list):
        return container
    return []


def build_payload_from_raw(cust: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Convert an exported Clover customer JSON object into a POST /customers payload."""
    source_id = str(cust.get("id", "")).strip()
    payload: dict[str, Any] = {}

    if cust.get("firstName"):
        payload["firstName"] = _trunc(cust["firstName"], 64)
    if cust.get("lastName"):
        payload["lastName"] = _trunc(cust["lastName"], 64)
    if cust.get("marketingAllowed") is not None:
        payload["marketingAllowed"] = bool(cust["marketingAllowed"])
    if cust.get("customerSince") not in (None, ""):
        try:
            payload["customerSince"] = int(cust["customerSince"])
        except (ValueError, TypeError):
            pass

    emails = []
    for e in _extract_elements(cust.get("emailAddresses")):
        if isinstance(e, dict) and e.get("emailAddress"):
            emails.append({"emailAddress": str(e["emailAddress"]).strip()})
    if emails:
        payload["emailAddresses"] = emails

    phones = []
    for p in _extract_elements(cust.get("phoneNumbers")):
        if isinstance(p, dict) and p.get("phoneNumber"):
            phones.append({"phoneNumber": str(p["phoneNumber"]).strip()})
    if phones:
        payload["phoneNumbers"] = phones

    addresses = []
    for a in _extract_elements(cust.get("addresses")):
        if not isinstance(a, dict):
            continue
        addr_obj = {}
        for key, max_len in (
            ("address1", 127),
            ("address2", 127),
            ("address3", 127),
            ("city", 127),
            ("state", 127),
            ("zip", 127),
            ("country", 127),
        ):
            val = _trunc(a.get(key), max_len)
            if val:
                addr_obj[key] = val
        if addr_obj:
            addresses.append(addr_obj)
    if addresses:
        payload["addresses"] = addresses

    meta = cust.get("metadata")
    if isinstance(meta, dict):
        clean_meta = {k: v for k, v in meta.items() if v not in (None, "")}
        if clean_meta:
            payload["metadata"] = clean_meta

    return source_id, payload


def build_payload_from_csv_row(row: dict[str, str], row_idx: int) -> tuple[str, dict[str, Any]]:
    """Convert a flattened CSV row into a POST /customers payload."""
    source_id = (row.get("id") or f"row_{row_idx}").strip()
    payload: dict[str, Any] = {}

    if row.get("firstName"):
        payload["firstName"] = _trunc(row["firstName"], 64)
    if row.get("lastName"):
        payload["lastName"] = _trunc(row["lastName"], 64)

    mkt = (row.get("marketingAllowed") or "").strip().lower()
    if mkt in ("true", "false"):
        payload["marketingAllowed"] = mkt == "true"

    if row.get("customerSinceMs"):
        try:
            payload["customerSince"] = int(row["customerSinceMs"])
        except ValueError:
            pass

    raw_emails = row.get("allEmails") or row.get("email") or ""
    emails = [{"emailAddress": e.strip()} for e in raw_emails.split(";") if e.strip()]
    if emails:
        payload["emailAddresses"] = emails

    raw_phones = row.get("allPhones") or row.get("phone") or ""
    phones = [{"phoneNumber": p.strip()} for p in raw_phones.split(";") if p.strip()]
    if phones:
        payload["phoneNumbers"] = phones

    addr_obj = {}
    for key in ("address1", "address2", "address3", "city", "state", "zip", "country"):
        val = _trunc(row.get(key), 127)
        if val:
            addr_obj[key] = val
    if addr_obj:
        payload["addresses"] = [addr_obj]

    meta: dict[str, Any] = {}
    for key in ("businessName", "note"):
        if row.get(key):
            meta[key] = row[key].strip()
    for int_key in ("dobYear", "dobMonth", "dobDay"):
        if row.get(int_key):
            try:
                meta[int_key] = int(row[int_key])
            except ValueError:
                pass
    if meta:
        payload["metadata"] = meta

    return source_id, payload


def iter_records(input_path: Path):
    """Yield (source_id, payload) tuples from a .jsonl or .csv export file."""
    suffix = input_path.suffix.lower()
    if suffix == ".jsonl":
        with input_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                cust = json.loads(line)
                yield build_payload_from_raw(cust)
    elif suffix == ".csv":
        with input_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, 1):
                yield build_payload_from_csv_row(row, idx)
    else:
        raise ValueError(f"Unsupported input format '{suffix}'. Use .jsonl or .csv.")


def load_done_ids(log_path: Path) -> set[str]:
    done: set[str] = set()
    if not log_path.is_file():
        return done
    with log_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                if entry.get("source_id"):
                    done.add(str(entry["source_id"]))
            except json.JSONDecodeError:
                continue
    return done


def _format_summary(payload: dict[str, Any], dest_id: str) -> str:
    name = f"{payload.get('firstName', '')} {payload.get('lastName', '')}".strip() or "(no name)"
    email = (payload.get("emailAddresses") or [{}])[0].get("emailAddress", "")
    phone = (payload.get("phoneNumbers") or [{}])[0].get("phoneNumber", "")
    return f"[{dest_id}] {name} | email={email} | phone={phone}"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import exported Clover customers (.jsonl or .csv) into a destination Clover merchant."
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-i", "--input", required=True, help="Path to exported .jsonl or .csv file")
    parser.add_argument("-m", "--merchant-id", help="Destination Clover Merchant ID")
    parser.add_argument("-t", "--token", help="Destination Clover API Token (Customers: Write)")
    parser.add_argument(
        "-r", "--region",
        choices=["us", "ca", "eu", "la", "sandbox"],
        help="Clover region shortcut (default: us)",
    )
    parser.add_argument("--base-url", help="Override Clover API base URL directly")
    parser.add_argument(
        "--workers",
        type=int,
        default=3,
        help="Concurrent worker threads (1-4, default: 3; Clover limit is 5/token)",
    )
    parser.add_argument(
        "--rate",
        type=float,
        default=10.0,
        help="Max requests per second across all workers (default: 10.0; Clover limit is 16/token)",
    )
    parser.add_argument("--limit", type=int, default=0, help="Max records to import in this run (0 = all)")
    parser.add_argument(
        "--test-count",
        type=int,
        default=3,
        help="Number of test records to import and verify before continuing (default: 3)",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Import only --test-count records (default 3) and exit so you can verify in Clover",
    )
    parser.add_argument(
        "-y", "--yes",
        action="store_true",
        help="Skip the interactive confirmation pause after the initial test records",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview the first 3 payloads without calling the Clover API",
    )
    parser.add_argument("--reset", action="store_true", help="Clear import log and start over")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = parse_args(argv)

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"Input file not found: {input_path}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(f"Dry-run preview from {input_path}:")
        for idx, (src_id, payload) in enumerate(iter_records(input_path), 1):
            print(f"\n--- Record {idx} (source_id={src_id}) ---")
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            if idx >= 3:
                break
        return 0

    dest_mid = resolve_credential(
        args.merchant_id,
        "CLOVER_DEST_MID",
        "Destination Clover Merchant ID (mId)",
    )
    dest_token = resolve_credential(
        args.token,
        "CLOVER_DEST_TOKEN",
        "Destination Clover API Token (Customers: Write)",
        secret=True,
    )
    base_url = resolve_base_url(args.region, args.base_url)

    workers = max(1, min(args.workers, 4))
    rate = max(0.5, min(args.rate, 14.0))
    test_count = max(1, args.test_count)

    log_dir = input_path.parent
    success_log = log_dir / f"{dest_mid}_import_done.jsonl"
    error_log = log_dir / f"{dest_mid}_import_errors.jsonl"

    if args.reset:
        for p in (success_log, error_log):
            if p.exists():
                p.unlink()
        print("Reset previous import logs.")

    done_ids = load_done_ids(success_log)
    limiter = GlobalRateLimiter(rate_per_sec=rate)
    # min_delay=0 on individual clients because GlobalRateLimiter coordinates pacing globally
    client = CloverClient(
        merchant_id=dest_mid,
        api_token=dest_token,
        base_url=base_url,
        min_delay=0.0,
    )

    pending: list[tuple[str, dict[str, Any]]] = []
    seen_in_file: set[str] = set()
    for src_id, payload in iter_records(input_path):
        if src_id:
            if src_id in seen_in_file or src_id in done_ids:
                continue
            seen_in_file.add(src_id)
        if not payload:
            continue
        pending.append((src_id, payload))
        if args.limit and len(pending) >= args.limit:
            break

    if not pending:
        print(f"Nothing to import — all records from {input_path} are already in {success_log}.")
        return 0

    print(
        f"Prepared {len(pending):,} record(s) from {input_path} -> merchant {dest_mid} ({base_url}). "
        f"Already imported: {len(done_ids):,}."
    )

    io_lock = threading.Lock()
    stats = {"imported": 0, "errors": 0}

    def process_one(item: tuple[str, dict[str, Any]], ok_f, err_f) -> tuple[bool, str]:
        src_id, payload = item
        limiter.acquire()
        try:
            created = client.create_customer(payload)
            dest_id = str(created.get("id", ""))
            with io_lock:
                ok_f.write(json.dumps({"source_id": src_id, "dest_id": dest_id}) + "\n")
                ok_f.flush()
                stats["imported"] += 1
            return True, _format_summary(payload, dest_id)
        except CloverAPIError as err:
            if err.status == 429:
                limiter.trigger_cooldown(5.0)
            with io_lock:
                err_f.write(
                    json.dumps(
                        {
                            "source_id": src_id,
                            "status": err.status,
                            "error": err.message,
                            "body": err.body,
                            "payload": payload,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                err_f.flush()
                stats["errors"] += 1
            return False, f"source_id={src_id}: HTTP {err.status} {err.message}"

    try:
        with (
            success_log.open("a", encoding="utf-8") as ok_f,
            error_log.open("a", encoding="utf-8") as err_f,
        ):
            # Step 1: Careful test batch (first 2-3 records) unless --yes was explicitly passed
            run_test_gate = args.test or (not args.yes and len(done_ids) == 0 and not args.limit)
            remaining = pending

            if run_test_gate:
                test_batch = pending[:test_count]
                remaining = pending[test_count:]
                print(f"\nRunning careful test import of {len(test_batch)} record(s) first...")
                for idx, item in enumerate(test_batch, 1):
                    ok, msg = process_one(item, ok_f, err_f)
                    status_tag = "OK" if ok else "ERR"
                    print(f"  Test {idx}/{len(test_batch)} [{status_tag}]: {msg}")

                if stats["errors"] > 0:
                    print(
                        f"\nTest import had {stats['errors']} error(s). Check {error_log} before continuing.",
                        file=sys.stderr,
                    )
                    return 2

                if args.test or not remaining:
                    print("\nTest import complete! Verify those customers in the destination Clover Dashboard.")
                    return 0

                answer = input(
                    f"\nTest import of {len(test_batch)} customer(s) succeeded. "
                    f"Verify them in Clover Dashboard, then type 'yes' to import the remaining "
                    f"{len(remaining):,} records (or press Enter to stop): "
                ).strip().lower()
                if answer not in ("y", "yes"):
                    print("Stopped after test import. Run the same command later to resume the rest.")
                    return 0

            # Step 2: Full concurrent rate-limited import
            if remaining:
                print(
                    f"\nImporting {len(remaining):,} customer(s) with {workers} worker(s) "
                    f"at max {rate:.1f} req/s..."
                )
                with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [pool.submit(process_one, item, ok_f, err_f) for item in remaining]
                    for fut in concurrent.futures.as_completed(futures):
                        ok, msg = fut.result()
                        if not ok:
                            print(f"  [Error] {msg}")
                        total_done = stats["imported"]
                        if total_done > 0 and total_done % 250 == 0:
                            print(
                                f"  Progress: {total_done:,} imported, {stats['errors']} error(s)..."
                            )

    except KeyboardInterrupt:
        print("\nInterrupted by user. Progress saved — run the same command to resume.")
        return 130

    print(
        f"\nImport finished: +{stats['imported']:,} imported, {stats['errors']} error(s). "
        f"Log: {success_log}"
    )
    return 0 if stats["errors"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
