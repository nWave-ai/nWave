"""The state of the trunk guard's file in a hook directory: absent, nwexpress's and current or stale, the predecessor
tool's guard to migrate, or foreign."""

from __future__ import annotations

from enum import Enum


class GuardState(Enum):
    ABSENT = "absent"
    STALE = "stale"
    CURRENT = "current"
    PREDECESSOR = "predecessor"
    FOREIGN = "foreign"
