"""`python -m eyeliner ...` is the same as the `eyeliner` command."""

import sys

from eyeliner.cli import main

if __name__ == "__main__":
    sys.exit(main())
