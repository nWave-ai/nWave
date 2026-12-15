"""Entry point for `python -m nwexpress`."""

import sys
from pathlib import Path


# nwexpress is a configuration of the nwcore engine: nwcore is read from the repository source that ships this
# nwexpress, as the nwdes modules are (domain/nwdes_source.py), so every run finds it whatever PYTHONPATH names.
_REPOSITORY_SOURCE = str(Path(__file__).resolve().parents[1])
if _REPOSITORY_SOURCE not in sys.path:
    sys.path.insert(0, _REPOSITORY_SOURCE)

from nwexpress.infrastructure.cli import main  # noqa: E402


main()
