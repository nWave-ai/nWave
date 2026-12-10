"""One entry of a run's slowest list: the seconds a testcase took, its phase and its name."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SlowTest:
    seconds: float
    phase: str
    test: str
