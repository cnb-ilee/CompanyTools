"""
KwickPOS Image Renamer (ID to Category_ItemName)
=================================================

Description:
    Renames already-downloaded KwickPOS menu item images (e.g., `15.jpg`, `57.jpg`)
    to `<Category>_<ItemName>.jpg` by reading `KwickPOS-ID`, `Category Name`, and
    `Item Name` strictly from the Items table of a KwickPOS menu export (`.csv` or `.xlsx`).

Requirements:
    - Python 3.8+ (built-in `csv` for `.csv` files)
    - `openpyxl` (`pip install openpyxl`) for `.xlsx` Excel files.

Usage:
    kwickpos-rename <image_folder> <menu_file> [--dry-run]
    python -m kwickpos_image_downloader rename <image_folder> <menu_file> [--dry-run]
    python src/kwickpos_image_downloader/RenameImages.py <image_folder> <menu_file> [--dry-run]
"""

import argparse
import os

try:
    from .kwickpos_menu import load_menu_items, sanitize_filename
    from .version import __version__
except ImportError:
    from kwickpos_menu import load_menu_items, sanitize_filename
    from version import __version__


def rename_images(image_folder: str, menu_path: str, dry_run: bool = False) -> None:
    """Rename <ID>.<ext> images in image_folder to <Category>_<ItemName>.<ext>."""
    if not os.path.isdir(image_folder):
        raise FileNotFoundError(f"Image folder not found: {image_folder}")

    items = load_menu_items(menu_path)
    if not items:
        raise ValueError(
            "No items found in menu file. Ensure it contains 'KwickPOS-ID', 'Category Name', and 'Item Name' columns."
        )

    print(f"Loaded {len(items)} menu items from '{menu_path}'.")
    print(f"Scanning '{image_folder}'{' (DRY RUN)' if dry_run else ''}...\n")

    renamed = 0
    skipped = 0

    for filename in sorted(os.listdir(image_folder)):
        stem, ext = os.path.splitext(filename)
        if not stem.isdigit():
            continue

        if stem not in items:
            print(f"[SKIP] {filename}: ID {stem} not found in menu Items table")
            skipped += 1
            continue

        category, item_name = items[stem]
        safe_cat = sanitize_filename(category)
        safe_item = sanitize_filename(item_name)
        base_new_name = f"{safe_cat}_{safe_item}"
        target_name = f"{base_new_name}{ext.lower()}"

        src_path = os.path.join(image_folder, filename)
        dst_path = os.path.join(image_folder, target_name)

        if os.path.exists(dst_path) and os.path.abspath(src_path) != os.path.abspath(dst_path):
            target_name = f"{base_new_name}_{stem}{ext.lower()}"
            dst_path = os.path.join(image_folder, target_name)

        print(f"[RENAME] {filename} -> {target_name}")
        if not dry_run:
            os.rename(src_path, dst_path)
        renamed += 1

    print("\n========== SUMMARY ==========")
    print(f"Renamed: {renamed}")
    print(f"Skipped: {skipped}")
    print("=============================")


def parse_args(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(
        description="Rename downloaded KwickPOS <ID>.jpg images to <Category>_<ItemName>.jpg."
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument("image_folder", help="Folder containing <ID>.jpg images.")
    parser.add_argument("menu_file", help="Path to KwickPOS menu export (.csv or .xlsx).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview renames without modifying any files.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for renaming downloaded KwickPOS images."""
    args = parse_args(argv)
    rename_images(args.image_folder, args.menu_file, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
