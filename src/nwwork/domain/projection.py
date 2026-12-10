"""The read-only projection of the work record: the one contract the board will read (ADR-WORK-001 4.4).

The projection holds the generation time in UTC, the configured trunk, the epics and the items, each
list ordered by (rank, id). It has no fetch time in this slice: there is no fetch record yet.
"""

from dataclasses import dataclass

from nwwork.domain.epic import Epic
from nwwork.domain.projected_item import ProjectedItem


@dataclass(frozen=True)
class Projection:
    generated_at: str
    trunk: str
    epics: tuple[Epic, ...]
    items: tuple[ProjectedItem, ...]
