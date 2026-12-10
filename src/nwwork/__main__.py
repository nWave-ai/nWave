"""Run the work record command: python -m nwwork."""

import sys

from nwwork.shell.cli import main


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
