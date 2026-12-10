"""The re-walk counts of one examination iteration: rows re-walked, rows kept, and rows that were met and became unmet after a fix."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IterationRewalk:
    re_walked: int
    kept: int
    broke_passed: int
