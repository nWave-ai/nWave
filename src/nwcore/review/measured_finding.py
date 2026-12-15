"""One finding as the measurement reads it: its declared fields and the reproduction its tool observed.

An empty field is a value the stored record does not hold, so it is counted as not recorded.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MeasuredFinding:
    mechanical: str = ""
    stage: str = ""
    reproduction: str = ""
