"""Unit tests for non-API logic in `kwickpos_image_downloader`."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from kwickpos_image_downloader.kwickpos_menu import (
    build_item_filename,
    load_items_from_rows,
    load_menu_items,
    sanitize_filename,
)
from kwickpos_image_downloader.RenameImages import rename_images


class TestKwickPOSMenu(unittest.TestCase):
    def test_sanitize_filename(self) -> None:
        self.assertEqual(sanitize_filename('Coffee/Tea: "Hot"?  '), "Coffee-Tea Hot")
        self.assertEqual(sanitize_filename("Item|Special... "), "Item-Special")

    def test_load_items_from_rows_strict_items_section(self) -> None:
        rows = [
            ["Categories"],
            ["KwickPOS-ID", "Category Name"],
            ["1", "Drinks"],
            [],
            ["Items"],
            ["KwickPOS-ID", "Category Name", "Item Name"],
            ["15.0", "BBQ", "Bulgogi"],
            ["16", "Drinks", "Coffee/Tea"],
            [],
            ["Modifiers"],
            ["KwickPOS-ID", "Modifier Name"],
            ["99", "Extra Cheese"],
        ]
        items = load_items_from_rows(rows)
        self.assertEqual(items, {"15": ("BBQ", "Bulgogi"), "16": ("Drinks", "Coffee/Tea")})

    def test_build_item_filename(self) -> None:
        menu = {"15": ("BBQ", "Bulgogi/Beef")}
        self.assertEqual(build_item_filename("15", "example_store", menu), "BBQ_Bulgogi-Beef.jpg")
        self.assertEqual(build_item_filename("99", "example_store", menu), "example_store_99.jpg")
        self.assertEqual(build_item_filename("99", "example_store", None), "example_store_99.jpg")

    def test_load_menu_items_csv_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "menu.csv"
            csv_path.write_text(
                "KwickPOS-ID,Category Name,Item Name\n10,Apps,Mandu\n",
                encoding="utf-8",
            )
            self.assertEqual(load_menu_items(str(csv_path)), {"10": ("Apps", "Mandu")})

            bad_ext = Path(tmp) / "menu.txt"
            bad_ext.write_text("hi", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_menu_items(str(bad_ext))

        with self.assertRaises(FileNotFoundError):
            load_menu_items("nonexistent_menu.csv")

    def test_rename_images_dry_run_and_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            menu_csv = tmp_path / "menu.csv"
            menu_csv.write_text(
                "KwickPOS-ID,Category Name,Item Name\n"
                "1,BBQ,Kalbi\n"
                "2,BBQ,Kalbi\n",
                encoding="utf-8",
            )
            img_dir = tmp_path / "images"
            img_dir.mkdir()
            (img_dir / "1.jpg").write_bytes(b"img1")
            (img_dir / "2.jpg").write_bytes(b"img2")
            (img_dir / "999.jpg").write_bytes(b"unknown")

            rename_images(str(img_dir), str(menu_csv), dry_run=True)
            self.assertTrue((img_dir / "1.jpg").exists())

            rename_images(str(img_dir), str(menu_csv), dry_run=False)
            self.assertTrue((img_dir / "BBQ_Kalbi.jpg").exists())
            self.assertTrue((img_dir / "BBQ_Kalbi_2.jpg").exists())
            self.assertTrue((img_dir / "999.jpg").exists())


if __name__ == "__main__":
    unittest.main()
