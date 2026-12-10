"""The judge owner that leaves the judges to the caller's check: the check runs every judge of its steps and refuses in its own
words. Only a caller that does so may choose it; the record path of the command line that runs the engine is the one such caller."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CheckOwnsJudges:
    """The caller's check runs every judge of its steps. It holds no judge and refuses in its own words."""
