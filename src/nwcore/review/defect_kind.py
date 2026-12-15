"""One closed defect kind of the learning loop (ADR-CORE-004 Amendment 2, A11): the class a free finding or an escape is
recorded under, with the first source that named it. A kind not in the table is recorded as new, never refused."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DefectKind:
    id: str
    text: str
    first_source: str
