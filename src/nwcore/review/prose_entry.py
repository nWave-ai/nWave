"""One declared bullet of a producer template that is not rendered from a row: the recipe, the lead text the bullet starts
with, and the reason class. The law that matches these leads with the template's bullets is in the architecture folder."""

from __future__ import annotations

from dataclasses import dataclass, field

from nwcore.review.prose_reason import ProseReason


@dataclass(frozen=True)
class ProseEntry:
    recipe: str
    lead: str
    reason: ProseReason = field(metadata={"parse": ProseReason})
