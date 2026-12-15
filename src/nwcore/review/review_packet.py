"""A review packet as the review log keeps it: the frozen identity of one candidate, with the journal size it was frozen at."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Packet:
    seq: int
    recorded_at: str
    candidate: str
    journal_records: int
    decision: str = ""
