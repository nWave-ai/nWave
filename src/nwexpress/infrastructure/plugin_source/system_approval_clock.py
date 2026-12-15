"""The system clock of the plugin add: the time now in UTC, to the second, as the text an approval is stamped with."""

from __future__ import annotations

from datetime import UTC, datetime


class SystemApprovalClock:
    def now(self) -> str:
        return datetime.now(UTC).replace(microsecond=0).isoformat()
