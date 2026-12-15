"""A danger-floor finding: a defect in one of the three floor classes (loss, silent-wrong, security), which blocks the verdict of
the candidate it names even when no printed question covers it (ADR-CORE-004 A3, A29). It cites an observation the review
recorded, and it names the owner that must fix it. The id (F1, F2, ...) is what the verdict derivation names as blocking.
"""

from __future__ import annotations

from dataclasses import dataclass


FINDING_OWNERS = ("oracle", "design", "implementation", "product")


@dataclass(frozen=True)
class FloorFinding:
    seq: int
    recorded_at: str
    subject: str
    id: str
    floor: str
    observation: str
    owner: str
    what: str
    why: str
    how: str
    locator: str
    journal_records: int = 0
