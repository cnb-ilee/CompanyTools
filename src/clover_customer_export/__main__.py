"""Package entrypoint for `python -m clover_customer_export`."""

from __future__ import annotations

import argparse
import sys

from . import export_customers, import_customers
from .version import __version__


def main(argv: list[str] | None = None) -> int:
    """Dispatch `python -m clover_customer_export <export|import> ...`."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        parser = argparse.ArgumentParser(
            prog="python -m clover_customer_export",
            description="Clover Customer Export & Migration Toolkit.",
        )
        parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
        parser.add_argument("command", choices=["export", "import"], help="Subcommand to run.")
        parser.print_help()
        return 0

    if args[0] in ("-v", "--version"):
        print(f"clover_customer_export {__version__}")
        return 0

    cmd, rest = args[0], args[1:]
    if cmd == "export":
        return export_customers.main(rest)
    if cmd == "import":
        return import_customers.main(rest)

    print(f"Unknown command '{cmd}'. Use 'export' or 'import'.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
