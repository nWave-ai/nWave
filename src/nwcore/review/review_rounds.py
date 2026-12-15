"""The review rounds of a delivery: one rejected reviewed commit is one round, however often it was rejected.

The limit is the catalog's, resolved project over global over the default by nwcore's ReviewLimit; this module keeps no
number. A round is a candidate a reviewer rejected: a rejection recorded twice for one candidate is the same round. There
is no clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.review.review_entry import ReviewEntry
    from nwcore.review.review_metrics import ReviewMetrics


LIMIT_SENTENCE = (
    "At the limit a finding returns to its owner with a decision on its class, "
    "not a further patch round."
)


@dataclass(frozen=True)
class ReviewRounds:
    count: int
    limit: int
    source: str

    @classmethod
    def of(
        cls, entries: Iterable[ReviewEntry], limit: int, source: str
    ) -> ReviewRounds:
        rejected = {entry.candidate for entry in entries if entry.outcome == "rejected"}
        return cls(len(rejected), limit, source)

    @property
    def at_limit(self) -> bool:
        return self.count >= self.limit

    def line(self, metrics: ReviewMetrics | None = None) -> str:
        head = f"review round {self.count} of {self.limit} ({self.source})."
        text = head if not self.at_limit else f"{head} {LIMIT_SENTENCE}"
        return text if metrics is None else f"{text} {metrics.line()}"
