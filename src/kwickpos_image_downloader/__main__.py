"""Package entrypoint for `python -m kwickpos_image_downloader`."""

from __future__ import annotations

import argparse
import sys

from . import DownloadImage, RenameImages, kwickpos_gui
from .version import __version__


def main(argv: list[str] | None = None) -> int:
    """Dispatch `python -m kwickpos_image_downloader [gui|download|rename]`."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        kwickpos_gui.main()
        return 0

    if args[0] in ("-h", "--help"):
        parser = argparse.ArgumentParser(
            prog="python -m kwickpos_image_downloader",
            description="KwickPOS / KwickMenu Image Downloader (defaults to GUI when no subcommand is given).",
        )
        parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
        parser.add_argument(
            "command",
            nargs="?",
            choices=["gui", "download", "rename"],
            default="gui",
            help="Subcommand to run (default: gui).",
        )
        parser.print_help()
        return 0

    if args[0] in ("-v", "--version"):
        print(f"kwickpos_image_downloader {__version__}")
        return 0

    cmd, rest = args[0], args[1:]
    if cmd == "gui":
        kwickpos_gui.main()
        return 0
    if cmd == "download":
        return DownloadImage.main(rest)
    if cmd == "rename":
        return RenameImages.main(rest)

    print(f"Unknown command '{cmd}'. Use 'gui', 'download', or 'rename'.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
