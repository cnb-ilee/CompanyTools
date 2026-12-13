"""Unit tests for non-API logic in `clover_customer_export`."""

from __future__ import annotations

import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from clover_customer_export.clover_client import load_dotenv, resolve_base_url
from clover_customer_export.export_customers import (
    finalize_csv,
    flatten_customer,
    has_customer_info,
)
from clover_customer_export.import_customers import (
    build_payload_from_csv_row,
    build_payload_from_raw,
)


class TestCloverClientHelpers(unittest.TestCase):
    def test_resolve_base_url_regions(self) -> None:
        self.assertEqual(resolve_base_url("us"), "https://api.clover.com")
        self.assertEqual(resolve_base_url("eu"), "https://api.eu.clover.com")
        self.assertEqual(resolve_base_url("sandbox"), "https://apisandbox.dev.clover.com")
        self.assertEqual(resolve_base_url(base_url="https://example.com/"), "https://example.com")
        with self.assertRaises(ValueError):
            resolve_base_url("unknown-region")

    def test_load_dotenv_does_not_overwrite_existing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text('FOO_TEST_VAR="from_file"\nBAR_TEST_VAR=hello\n', encoding="utf-8")
            old_foo = os.environ.get("FOO_TEST_VAR")
            old_bar = os.environ.get("BAR_TEST_VAR")
            try:
                os.environ["FOO_TEST_VAR"] = "existing"
                os.environ.pop("BAR_TEST_VAR", None)
                loaded = load_dotenv(env_path)
                self.assertEqual(loaded["FOO_TEST_VAR"], "from_file")
                self.assertEqual(os.environ["FOO_TEST_VAR"], "existing")
                self.assertEqual(os.environ["BAR_TEST_VAR"], "hello")
            finally:
                if old_foo is None:
                    os.environ.pop("FOO_TEST_VAR", None)
                else:
                    os.environ["FOO_TEST_VAR"] = old_foo
                if old_bar is None:
                    os.environ.pop("BAR_TEST_VAR", None)
                else:
                    os.environ["BAR_TEST_VAR"] = old_bar


class TestExportLogic(unittest.TestCase):
    def test_flatten_customer_full(self) -> None:
        cust = {
            "id": "CUST123",
            "firstName": "Jane",
            "lastName": "Doe",
            "marketingAllowed": True,
            "customerSince": 1700000000000,
            "emailAddresses": {"elements": [{"emailAddress": "jane@example.com"}, {"emailAddress": "alt@example.com"}]},
            "phoneNumbers": {"elements": [{"phoneNumber": "555-0100"}]},
            "addresses": {"elements": [{"address1": "123 Main St", "city": "Atlanta", "state": "GA", "zip": "30301"}]},
            "metadata": {"businessName": "Jane Co", "dobYear": 1990, "dobMonth": 5, "dobDay": 12, "note": "VIP"},
        }
        flat = flatten_customer(cust)
        self.assertEqual(flat["id"], "CUST123")
        self.assertEqual(flat["email"], "jane@example.com")
        self.assertEqual(flat["allEmails"], "jane@example.com; alt@example.com")
        self.assertEqual(flat["phone"], "555-0100")
        self.assertEqual(flat["businessName"], "Jane Co")
        self.assertEqual(flat["dobYear"], 1990)
        self.assertEqual(flat["customerSinceIso"], "2023-11-14T22:13:20Z")

    def test_has_customer_info_filters_blank_stubs(self) -> None:
        self.assertFalse(has_customer_info({"id": "STUB1"}))
        self.assertFalse(has_customer_info({"id": "STUB2", "firstName": "  ", "metadata": {"note": ""}}))
        self.assertTrue(has_customer_info({"id": "OK1", "firstName": "Kim"}))
        self.assertTrue(has_customer_info({"id": "OK2", "phoneNumbers": [{"phoneNumber": "5551234"}]}))

    def test_finalize_csv_dedupes_filters_and_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "MID_customers_raw.jsonl"
            csv_path = tmp_path / "MID_customers.csv"
            records = [
                {"id": "1", "firstName": "Alice"},
                {"id": "1", "firstName": "Alice Duplicate"},
                {"id": "2"},  # blank card-swipe stub
                {"id": "3", "lastName": "Bob", "emailAddresses": [{"emailAddress": "bob@example.com"}]},
                {"id": "4", "firstName": "Carol"},
            ]
            raw_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

            raw_count, unique_count, clean_count = finalize_csv(raw_path, csv_path, chunk_size=2)
            self.assertEqual(raw_count, 5)
            self.assertEqual(unique_count, 4)
            self.assertEqual(clean_count, 3)

            part1 = tmp_path / "MID_customers_clean_part_001.csv"
            part2 = tmp_path / "MID_customers_clean_part_002.csv"
            self.assertTrue(part1.is_file())
            self.assertTrue(part2.is_file())

            with part1.open("r", encoding="utf-8-sig", newline="") as f:
                rows1 = list(csv.DictReader(f))
            with part2.open("r", encoding="utf-8-sig", newline="") as f:
                rows2 = list(csv.DictReader(f))
            self.assertEqual([r["id"] for r in rows1], ["1", "3"])
            self.assertEqual([r["id"] for r in rows2], ["4"])


class TestImportPayloadBuilders(unittest.TestCase):
    def test_build_payload_from_raw_truncates_and_cleans(self) -> None:
        raw = {
            "id": "SRC1",
            "firstName": "A" * 80,
            "lastName": "Lee",
            "marketingAllowed": True,
            "customerSince": "1700000000000",
            "emailAddresses": {"elements": [{"emailAddress": "a@b.com"}]},
            "phoneNumbers": {"elements": [{"phoneNumber": "1234567890"}]},
            "addresses": {"elements": [{"address1": "100 Main", "city": "NYC"}]},
            "metadata": {"businessName": "Test", "empty": ""},
        }
        src_id, payload = build_payload_from_raw(raw)
        self.assertEqual(src_id, "SRC1")
        self.assertEqual(len(payload["firstName"]), 64)
        self.assertEqual(payload["customerSince"], 1700000000000)
        self.assertEqual(payload["metadata"], {"businessName": "Test"})

    def test_build_payload_from_csv_row(self) -> None:
        row = {
            "id": "ROW1",
            "firstName": "Min",
            "lastName": "Park",
            "marketingAllowed": "false",
            "allEmails": "min@example.com; second@example.com",
            "phone": "555-9999",
            "city": "Seoul",
            "dobYear": "1985",
            "note": "Regular",
        }
        src_id, payload = build_payload_from_csv_row(row, 1)
        self.assertEqual(src_id, "ROW1")
        self.assertFalse(payload["marketingAllowed"])
        self.assertEqual(len(payload["emailAddresses"]), 2)
        self.assertEqual(payload["metadata"], {"note": "Regular", "dobYear": 1985})


if __name__ == "__main__":
    unittest.main()
