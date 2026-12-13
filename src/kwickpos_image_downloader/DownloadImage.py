"""
KwickPOS / KwickMenu Online Order Image Scraper & Downloader (CLI)
===================================================================

Description:
    Command-line interface for downloading sequential menu item images from a
    KwickPOS / KwickMenu online ordering site (`https://<store>.kwickmenu.com/img/`).
    Delegates core downloading and menu parsing to `kwickpos_downloader` and
    `kwickpos_menu`.

Key Features:
    - Accepts customer/store name, start/end ID range (default 1–200), and an
      optional KwickPOS menu export (`.csv` or `.xlsx`).
    - When a menu file is provided, names images `<Category>_<ItemName>.jpg`
      (matching KwickPOS-ID strictly against the Items table).
    - Without a menu file, names images `<store_name>_<id>.jpg`.
    - Discards placeholder block images under 50 bytes and stops gracefully
      after 10 consecutive missing/invalid images.

Requirements:
    pip install requests openpyxl

Usage:
    kwickpos-download <store_name> [start_number] [end_number] [--menu MENU_FILE]
    python -m kwickpos_image_downloader download <store_name> [start_number] [end_number] [--menu MENU_FILE]
    python src/kwickpos_image_downloader/DownloadImage.py <store_name> [start_number] [end_number] [--menu MENU_FILE]
"""

import argparse
import re

try:
    from .kwickpos_downloader import (
        DEFAULT_MAX_DELAY,
        DEFAULT_MIN_DELAY,
        download_images,
    )
    from .kwickpos_menu import load_menu_items
    from .version import __version__
except ImportError:
    from kwickpos_downloader import (
        DEFAULT_MAX_DELAY,
        DEFAULT_MIN_DELAY,
        download_images,
    )
    from kwickpos_menu import load_menu_items
    from version import __version__


def parse_args(argv: list[str] | None = None):
    """Parse and validate command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Download sequential menu images from a KwickMenu online ordering store."
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "store_name",
        help="Store/customer subdomain name on kwickmenu.com (e.g., 'example_store').",
    )
    parser.add_argument(
        "start_number",
        nargs="?",
        type=int,
        default=1,
        help="Starting image number (default: 1).",
    )
    parser.add_argument(
        "end_number",
        nargs="?",
        type=int,
        default=200,
        help="Ending image number, inclusive (default: 200).",
    )
    parser.add_argument(
        "-m",
        "--menu",
        default=None,
        help="Optional KwickPOS menu export (.csv or .xlsx) for Category_ItemName.jpg naming.",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Optional custom output folder (default: <store_name>_Images).",
    )
    parser.add_argument(
        "--min-delay",
        type=float,
        default=DEFAULT_MIN_DELAY,
        help=f"Minimum delay in seconds between requests (default: {DEFAULT_MIN_DELAY}).",
    )
    parser.add_argument(
        "--max-delay",
        type=float,
        default=DEFAULT_MAX_DELAY,
        help=f"Maximum delay in seconds between requests (default: {DEFAULT_MAX_DELAY}).",
    )

    args = parser.parse_args(argv)

    store = args.store_name.strip().lower()
    if not re.fullmatch(r"[a-z0-9-]+", store):
        parser.error("store_name must contain only letters, numbers, or hyphens.")

    if args.start_number < 0:
        parser.error("start_number must be 0 or greater.")
    if args.end_number < args.start_number:
        parser.error("end_number must be greater than or equal to start_number.")
    if args.min_delay < 0 or args.max_delay < args.min_delay:
        parser.error("Delays must be >= 0 and max-delay must be >= min-delay.")

    args.store_name = store
    return args


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for downloading KwickPOS menu images."""
    cli_args = parse_args(argv)
    menu_items = load_menu_items(cli_args.menu) if cli_args.menu else None
    summary = download_images(
        customer_name=cli_args.store_name,
        start_number=cli_args.start_number,
        end_number=cli_args.end_number,
        save_folder=cli_args.output,
        menu_items=menu_items,
        min_delay=cli_args.min_delay,
        max_delay=cli_args.max_delay,
    )
    return 0 if not summary.get("stopped_early") or summary.get("reason") == "consecutive_missing" else 1


if __name__ == "__main__":
    raise SystemExit(main())
