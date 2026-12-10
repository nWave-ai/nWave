"""A review observation: evidence the reviewer recorded. A danger-floor finding cites one by its id (R1, R2, ...).

The id is the position of the observation among the workspace's observations, so it is stable once written.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewObservation:
    seq: int
    recorded_at: str
    id: str
    text: str
    journal_records: int = 0
