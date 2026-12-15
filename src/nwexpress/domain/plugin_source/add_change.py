"""What one add does to the lock: a plugin the lock did not hold, a plugin whose pin moved, an approval recorded on a pin that held, or nothing."""

from __future__ import annotations

from enum import StrEnum


class AddChange(StrEnum):
    ADDED = "added"
    REPLACED = "replaced"
    APPROVED = "approved"
    UNCHANGED = "unchanged"
