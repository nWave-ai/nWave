"""Where a declared path leads from the project root: to a file inside it, to no file, or outside it."""

from __future__ import annotations

from enum import Enum


class FileLocation(Enum):
    PRESENT = "present"
    MISSING = "missing"
    OUTSIDE = "outside"
