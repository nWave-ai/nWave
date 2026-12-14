"""The driven port of the clock an approval is stamped with: the time now as text, in UTC to the second.

The add reads the clock once per call and turns the text into an ApprovalTime, so a clock that answers anything else is refused
loudly. The shell composes the system clock; the oracle composes a fixed one, so no test depends on the wall clock.
"""

from __future__ import annotations

from typing import Protocol


class ApprovalClock(Protocol):
    def now(self) -> str: ...
