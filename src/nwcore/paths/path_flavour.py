"""How the host spells a path, and whether the host is Windows: both are read at call time, so a test injects them."""

from __future__ import annotations

import sys
from enum import Enum


class PathFlavour(Enum):
    """How the host spells a path: Windows takes either separator and ignores letter case; POSIX does neither."""

    POSIX = "posix"
    WINDOWS = "windows"


def on_windows() -> bool:
    """Whether the examiner runs on Windows. Read at call time, so the platform facts can be injected in a test."""
    return sys.platform == "win32"


def host_flavour() -> PathFlavour:
    """The spelling of paths on this host, read at call time from the same platform name as on_windows."""
    return PathFlavour.WINDOWS if on_windows() else PathFlavour.POSIX
