"""The default clock: the present UTC time to whole seconds, in the ISO form a record is stamped with.

It is the same stamp format the nwexpress recorder writes, so a wrapper that switches adapters keeps the record format.
"""

from __future__ import annotations

from datetime import UTC, datetime


class SystemClock:
    def now(self) -> str:
        return datetime.now(UTC).isoformat(timespec="seconds")
