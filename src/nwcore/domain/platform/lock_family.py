"""The file lock a host offers: an advisory lock on the whole file, a lock on one byte range, or none at all."""

from __future__ import annotations

from enum import Enum


class LockFamily(Enum):
    ADVISORY = "advisory"
    BYTE_RANGE = "byte-range"
    NONE = "none"
