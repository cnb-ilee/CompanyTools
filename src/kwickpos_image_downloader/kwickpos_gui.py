"""
KwickPOS Image Downloader — Desktop GUI (.exe Entrypoint)
=========================================================

Description:
    Tkinter desktop user interface for downloading menu item images from
    KwickPOS / KwickMenu online ordering sites.

    Inputs:
    - Customer Name (store subdomain, e.g., 'example_store')
    - Item Range (default: 1 to 200)
    - Optional KwickPOS Excel/CSV Menu File:
        * Provided: saves images as <Category>_<ItemName>.jpg
          (matching KwickPOS-ID strictly against the Items table).
        * Not provided: saves images as <CustomerName>_<ID>.jpg.
    - Output Folder (defaults to <CustomerName>_Images)

    Built-in protections:
    - Rejects blank/placeholder images under 50 bytes as failures.
    - Stops gracefully after 10 consecutive missing/invalid images or HTTP 429.

Requirements:
    pip install requests openpyxl pyinstaller
"""

import os
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

try:
    from .kwickpos_downloader import download_images
    from .kwickpos_menu import load_menu_items
    from .version import __version__
except ImportError:
    from kwickpos_downloader import download_images
    from kwickpos_menu import load_menu_items
    from version import __version__


class KwickPOSDownloaderApp:
    """Desktop GUI for KwickPOS menu image downloading."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"KwickPOS Image Downloader v{__version__}")
        self.root.geometry("680x560")
        self.root.minsize(600, 480)

        self.ui_queue: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self.worker_thread: threading.Thread | None = None
        self.custom_output_edited = False

        self.customer_var = tk.StringVar()
        self.start_var = tk.StringVar(value="1")
        self.end_var = tk.StringVar(value="200")
        self.menu_file_var = tk.StringVar()
        self.output_dir_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready.")

        self.customer_var.trace_add("write", self._on_customer_change)

        self._build_ui()
        self._poll_queue()

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=14)
        main.pack(fill=tk.BOTH, expand=True)

        # Form section
        form = ttk.LabelFrame(main, text="Download Settings", padding=12)
        form.pack(fill=tk.X)
        form.columnconfigure(1, weight=1)

        # Customer Name
        ttk.Label(form, text="Customer Name:").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Entry(form, textvariable=self.customer_var).grid(
            row=0, column=1, columnspan=2, sticky=tk.EW, padx=(8, 0), pady=4
        )

        # Item Range
        ttk.Label(form, text="Item Range:").grid(row=1, column=0, sticky=tk.W, pady=4)
        range_frame = ttk.Frame(form)
        range_frame.grid(row=1, column=1, columnspan=2, sticky=tk.W, padx=(8, 0), pady=4)
        ttk.Label(range_frame, text="Start:").pack(side=tk.LEFT)
        ttk.Entry(range_frame, textvariable=self.start_var, width=8).pack(side=tk.LEFT, padx=(4, 14))
        ttk.Label(range_frame, text="End:").pack(side=tk.LEFT)
        ttk.Entry(range_frame, textvariable=self.end_var, width=8).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Label(range_frame, text="(Default: 1 – 200)", foreground="#666").pack(
            side=tk.LEFT, padx=(12, 0)
        )

        # Optional Excel/CSV File
        ttk.Label(form, text="Menu Excel/CSV (Optional):").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Entry(form, textvariable=self.menu_file_var).grid(
            row=2, column=1, sticky=tk.EW, padx=(8, 6), pady=4
        )
        menu_btns = ttk.Frame(form)
        menu_btns.grid(row=2, column=2, sticky=tk.E, pady=4)
        ttk.Button(menu_btns, text="Browse...", command=self._browse_menu).pack(side=tk.LEFT)
        ttk.Button(menu_btns, text="Clear", command=lambda: self.menu_file_var.set("")).pack(
            side=tk.LEFT, padx=(4, 0)
        )

        # Output Folder
        ttk.Label(form, text="Output Folder:").grid(row=3, column=0, sticky=tk.W, pady=4)
        output_entry = ttk.Entry(form, textvariable=self.output_dir_var)
        output_entry.grid(row=3, column=1, sticky=tk.EW, padx=(8, 6), pady=4)
        output_entry.bind("<KeyRelease>", lambda _e: setattr(self, "custom_output_edited", True))
        ttk.Button(form, text="Browse...", command=self._browse_output).grid(
            row=3, column=2, sticky=tk.E, pady=4
        )

        # Action Buttons
        btn_frame = ttk.Frame(main, padding=(0, 10))
        btn_frame.pack(fill=tk.X)

        self.start_btn = ttk.Button(btn_frame, text="Start Download", command=self._start_download)
        self.start_btn.pack(side=tk.LEFT)

        self.stop_btn = ttk.Button(
            btn_frame, text="Stop", command=self._stop_download, state=tk.DISABLED
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.open_btn = ttk.Button(btn_frame, text="Open Output Folder", command=self._open_output)
        self.open_btn.pack(side=tk.RIGHT)

        # Progress bar & status
        self.progress = ttk.Progressbar(main, mode="determinate")
        self.progress.pack(fill=tk.X)
        ttk.Label(main, textvariable=self.status_var).pack(anchor=tk.W, pady=(4, 8))

        # Log output
        log_frame = ttk.LabelFrame(main, text="Activity Log", padding=6)
        log_frame.pack(fill=tk.BOTH, expand=True)
        self.log_box = scrolledtext.ScrolledText(log_frame, state=tk.DISABLED, height=14, wrap=tk.WORD)
        self.log_box.pack(fill=tk.BOTH, expand=True)

    def _on_customer_change(self, *_args) -> None:
        if not self.custom_output_edited:
            name = self.customer_var.get().strip().lower()
            self.output_dir_var.set(f"{name}_Images" if name else "")

    def _browse_menu(self) -> None:
        path = filedialog.askopenfilename(
            title="Select KwickPOS Menu Export",
            filetypes=[("Excel / CSV files", "*.xlsx *.xlsm *.csv"), ("All files", "*.*")],
        )
        if path:
            self.menu_file_var.set(path)

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(title="Select Output Folder")
        if path:
            self.custom_output_edited = True
            self.output_dir_var.set(path)

    def _open_output(self) -> None:
        folder = self.output_dir_var.get().strip()
        if folder and os.path.isdir(folder):
            os.startfile(os.path.abspath(folder))
        else:
            messagebox.showinfo("Output Folder", "Output folder does not exist yet.")

    def _append_log(self, text: str) -> None:
        self.log_box.configure(state=tk.NORMAL)
        self.log_box.insert(tk.END, text + "\n")
        self.log_box.see(tk.END)
        self.log_box.configure(state=tk.DISABLED)

    def _start_download(self) -> None:
        customer = self.customer_var.get().strip().lower()
        if not customer or not re.fullmatch(r"[a-z0-9-]+", customer):
            messagebox.showerror(
                "Invalid Customer Name",
                "Enter a valid customer subdomain (letters, numbers, or hyphens only).",
            )
            return

        try:
            start_num = int(self.start_var.get().strip())
            end_num = int(self.end_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid Range", "Start and End must be whole numbers.")
            return

        if start_num < 0 or end_num < start_num:
            messagebox.showerror(
                "Invalid Range", "Start must be >= 0 and End must be >= Start."
            )
            return

        menu_path = self.menu_file_var.get().strip()
        menu_items = None
        if menu_path:
            try:
                menu_items = load_menu_items(menu_path)
                if not menu_items:
                    messagebox.showwarning(
                        "Menu Warning",
                        "No items found in the Items table of that file. Falling back to customer_id naming.",
                    )
                    menu_items = None
            except Exception as exc:  # noqa: BLE001 - show any menu-parse failure to the user
                messagebox.showerror("Menu File Error", str(exc))
                return

        output_dir = self.output_dir_var.get().strip() or f"{customer}_Images"

        self.log_box.configure(state=tk.NORMAL)
        self.log_box.delete("1.0", tk.END)
        self.log_box.configure(state=tk.DISABLED)

        self.stop_event.clear()
        self.progress["value"] = 0
        self.status_var.set("Downloading...")
        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)

        def worker() -> None:
            try:
                summary = download_images(
                    customer_name=customer,
                    start_number=start_num,
                    end_number=end_num,
                    save_folder=output_dir,
                    menu_items=menu_items,
                    log_fn=lambda msg: self.ui_queue.put(("log", msg)),
                    progress_fn=lambda cur, tot: self.ui_queue.put(("progress", (cur, tot))),
                    stop_event=self.stop_event,
                )
                self.ui_queue.put(("done", summary))
            except Exception as exc:  # noqa: BLE001 - report worker failures to the GUI thread
                self.ui_queue.put(("error", str(exc)))

        self.worker_thread = threading.Thread(target=worker, daemon=True)
        self.worker_thread.start()

    def _stop_download(self) -> None:
        self.stop_event.set()
        self.status_var.set("Stopping...")
        self.stop_btn.configure(state=tk.DISABLED)

    def _poll_queue(self) -> None:
        while True:
            try:
                kind, payload = self.ui_queue.get_nowait()
            except queue.Empty:
                break

            if kind == "log":
                self._append_log(payload)
            elif kind == "progress":
                cur, tot = payload
                pct = (cur / tot * 100) if tot else 100
                self.progress["value"] = pct
                self.status_var.set(f"Processing {cur} / {tot}...")
            elif kind == "done":
                self.start_btn.configure(state=tk.NORMAL)
                self.stop_btn.configure(state=tk.DISABLED)
                self.status_var.set(
                    f"Finished ({payload['reason']}) — Downloaded: {payload['downloaded']}, "
                    f"Skipped: {payload['skipped']}, Failed: {payload['failed']}"
                )
            elif kind == "error":
                self.start_btn.configure(state=tk.NORMAL)
                self.stop_btn.configure(state=tk.DISABLED)
                self.status_var.set("Error occurred.")
                messagebox.showerror("Download Error", payload)

        self.root.after(100, self._poll_queue)


def main() -> None:
    root = tk.Tk()
    KwickPOSDownloaderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
