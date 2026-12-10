"""A review verdict as the review log keeps it: the outcome given to one candidate by one reviewer."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Verdict:
    seq: int
    recorded_at: str
    reviewer: str
    outcome: str
    candidate: str
    journal_records: int
    # Read-only: verdict lines written while the basis rule existed still hold it; the verb no longer writes one.
    basis: str = ""

    def describe(self) -> str:
        return f"{self.outcome} by {self.reviewer} for {self.candidate}"
