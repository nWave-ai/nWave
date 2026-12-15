"""One current record as a brief shows it: its sequence number, its step id and title, its revision, the cause of its stale
label when it is stale, and the body lines the shell rendered for it. A plain value; nothing is read from the journal here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BriefStep:
    seq: int
    step_id: str
    title: str
    revision: int
    stale_cause: str | None
    body: tuple[str, ...]
