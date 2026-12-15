"""The status of the observed candidate: a verdict holds for it, other candidates were judged, or none was judged.

The sum type ReviewStatus and its three variants stay in this one file, as the owner's layout rule requires.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.held_verdict import HeldVerdict
    from nwcore.review.review_facts import ReviewFacts


@dataclass(frozen=True)
class NoVerdict:
    """No candidate was judged."""


@dataclass(frozen=True)
class Holds:
    """The verdict that names the observed candidate holds for it."""

    verdict: HeldVerdict


@dataclass(frozen=True)
class Stale:
    """Other candidates were judged, and none names the observed candidate."""


ReviewStatus = NoVerdict | Holds | Stale


def review_status(facts: ReviewFacts) -> ReviewStatus:
    if facts.held is not None:
        return Holds(facts.held)
    if facts.verdicted - {facts.current}:
        return Stale()
    return NoVerdict()
