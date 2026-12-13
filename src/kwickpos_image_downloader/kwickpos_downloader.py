"""
KwickPOS / KwickMenu Image Downloader Core Module
=================================================

Description:
    Reusable downloader engine for fetching sequential menu item images from
    `https://<customer_name>.kwickmenu.com/img/<id>.jpg`.

    Features:
    - Optional KwickPOS menu integration (`.csv` / `.xlsx`) to name downloaded
      files as `<Category>_<ItemName>.jpg` (falls back to `<customer>_<id>.jpg`
      when no menu file is provided or an ID is absent from the Items table).
    - Placeholder / blank-image filtering: responses smaller than 50 bytes
      (e.g., 42-byte blank placeholder images) are treated as failures, removed
      if present, and counted toward the 10-consecutive-missing graceful exit.
    - Rate-limit protection (randomized delay and HTTP 429 stop).
    - GUI-friendly progress, logging, and cancellation callbacks.

Requirements:
    pip install requests
"""

import os
import random
import threading
import time
from collections.abc import Callable

import requests

try:
    from .kwickpos_menu import build_item_filename
except ImportError:
    from kwickpos_menu import build_item_filename

DEFAULT_MIN_DELAY = 0.5
DEFAULT_MAX_DELAY = 1.5
MAX_CONSECUTIVE_MISSING = 10
MIN_IMAGE_BYTES = 50


def _resolve_target_path(
    save_folder: str,
    target_filename: str,
    item_id: str,
) -> str:
    """Return a non-colliding target path inside `save_folder`."""
    dst_path = os.path.join(save_folder, target_filename)
    if os.path.exists(dst_path) and os.path.getsize(dst_path) < MIN_IMAGE_BYTES:
        # Remove stale placeholder file so it can be replaced/cleaned
        os.remove(dst_path)
    return dst_path


def download_images(
    customer_name: str,
    start_number: int = 1,
    end_number: int = 200,
    save_folder: str | None = None,
    menu_items: dict[str, tuple[str, str]] | None = None,
    min_delay: float = DEFAULT_MIN_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    min_image_bytes: int = MIN_IMAGE_BYTES,
    max_consecutive_missing: int = MAX_CONSECUTIVE_MISSING,
    log_fn: Callable[[str], None] = print,
    progress_fn: Callable[[int, int], None] | None = None,
    stop_event: threading.Event | None = None,
) -> dict[str, object]:
    """
    Download sequential images from `<customer_name>.kwickmenu.com/img/`.

    Returns a summary dictionary with counts and stop reason.
    """
    store = customer_name.strip().lower()
    if not save_folder:
        save_folder = f"{store}_Images"

    base_url = f"https://{store}.kwickmenu.com/img/"
    os.makedirs(save_folder, exist_ok=True)

    total = max(0, end_number - start_number + 1)
    log_fn(f"Customer: {store} ({base_url})")
    log_fn(f"Range:    {start_number} to {end_number}")
    log_fn(f"Output:   {os.path.abspath(save_folder)}")
    if menu_items is not None:
        log_fn(f"Menu IDs: {len(menu_items)} items loaded (naming: Category_ItemName.jpg)")
    else:
        log_fn(f"Naming:   {store}_<id>.jpg")
    log_fn("")

    downloaded = 0
    skipped = 0
    failed = 0
    consecutive_missing = 0
    stopped_early = False
    reason = "completed"

    with requests.Session() as session:
        session.headers.update({"User-Agent": "Mozilla/5.0"})

        for idx, i in enumerate(range(start_number, end_number + 1), start=1):
            if stop_event and stop_event.is_set():
                log_fn("\n[INFO] Stopped by user.")
                stopped_early = True
                reason = "cancelled"
                break

            item_id = str(i)
            remote_filename = f"{item_id}.jpg"
            image_url = base_url + remote_filename
            target_filename = build_item_filename(item_id, store, menu_items, ext=".jpg")
            save_path = _resolve_target_path(save_folder, target_filename, item_id)

            # Skip valid existing files (>= min_image_bytes)
            if os.path.exists(save_path) and os.path.getsize(save_path) >= min_image_bytes:
                log_fn(f"[SKIP] {target_filename} already exists")
                skipped += 1
                consecutive_missing = 0
                if progress_fn:
                    progress_fn(idx, total)
                continue

            try:
                response = session.get(image_url, timeout=20)

                if response.status_code == 200:
                    content_type = response.headers.get("Content-Type", "")
                    content_size = len(response.content)

                    if not content_type.lower().startswith("image/"):
                        log_fn(f"[FAIL] {remote_filename} is not an image ({content_type})")
                        failed += 1
                        consecutive_missing += 1
                    elif content_size < min_image_bytes:
                        # Tiny placeholder block image (< 50 bytes) -> treat as missing/fail
                        if os.path.exists(save_path):
                            os.remove(save_path)
                        log_fn(
                            f"[FAIL] {remote_filename} is too small ({content_size} bytes < {min_image_bytes} bytes); discarded"
                        )
                        failed += 1
                        consecutive_missing += 1
                    else:
                        with open(save_path, "wb") as file:
                            file.write(response.content)

                        log_fn(f"[OK] {remote_filename} -> {target_filename} ({content_size:,} bytes)")
                        downloaded += 1
                        consecutive_missing = 0

                elif response.status_code == 404:
                    log_fn(f"[NOT FOUND] {remote_filename} (HTTP 404)")
                    failed += 1
                    consecutive_missing += 1

                elif response.status_code == 429:
                    log_fn("[WARNING] Server rate limit detected (HTTP 429). Stopping.")
                    failed += 1
                    stopped_early = True
                    reason = "rate_limited"
                    break

                else:
                    log_fn(f"[ERROR] {remote_filename}: HTTP {response.status_code}")
                    failed += 1

            except requests.RequestException as e:
                log_fn(f"[ERROR] {remote_filename}: {e}")
                failed += 1

            if progress_fn:
                progress_fn(idx, total)

            if consecutive_missing >= max_consecutive_missing:
                log_fn(
                    f"\n[INFO] {max_consecutive_missing} consecutive missing/invalid images. Stopping gracefully."
                )
                stopped_early = True
                reason = "consecutive_missing"
                break

            # Polite delay between requests
            if i < end_number and max_delay > 0:
                delay = random.uniform(min_delay, max_delay)
                if stop_event:
                    if stop_event.wait(delay):
                        log_fn("\n[INFO] Stopped by user.")
                        stopped_early = True
                        reason = "cancelled"
                        break
                else:
                    time.sleep(delay)

    log_fn("\n========== SUMMARY ==========")
    log_fn(f"Downloaded: {downloaded}")
    log_fn(f"Skipped:    {skipped}")
    log_fn(f"Failed:     {failed}")
    log_fn("=============================")

    return {
        "downloaded": downloaded,
        "skipped": skipped,
        "failed": failed,
        "stopped_early": stopped_early,
        "reason": reason,
        "output_folder": os.path.abspath(save_folder),
    }
