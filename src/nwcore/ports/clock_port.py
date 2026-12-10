"""The clock port: the present time as the text a record is stamped with."""

from __future__ import annotations

from typing import Protocol


class ClockPort(Protocol):
    def now(self) -> str: ...
