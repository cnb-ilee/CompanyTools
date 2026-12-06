"""Package entrypoint for ``python -m diff_pos_menus``."""

import sys

from diff_pos_menus.cli import main

if __name__ == "__main__":
    sys.exit(main())
