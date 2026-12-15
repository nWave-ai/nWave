"""A report that exists but is not a JUnit report: the reason it is not one, as the reader states it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnreadableReport:
    reason: str
