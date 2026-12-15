"""The kinds of condition that keep one finished delivery from being reclaimed."""

from __future__ import annotations

from enum import Enum


class BlockerKind(Enum):
    PROTECTED = "protected"
    CHECKED_OUT = "checked-out"
    DIRTY = "dirty"
    IGNORED = "ignored"
    UNINTEGRATED = "unintegrated"
    MERGE = "merge"
