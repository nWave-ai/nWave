"""A review note: a defect outside the printed questions, kept for the record. A note never blocks a verdict (ADR-CORE-004 A29).

The text is stored as given, word for word.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewNote:
    seq: int
    recorded_at: str
    subject: str
    what: str
    why: str
    how: str
    locator: str
    journal_records: int = 0
