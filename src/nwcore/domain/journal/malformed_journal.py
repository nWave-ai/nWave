"""A journal whose bytes hold a line that is not a record: the line of the file that is not a record, and why it is not one."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MalformedJournal:
    line: int
    reason: str
