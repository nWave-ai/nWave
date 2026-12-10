"""The recorded outcome of a derived verdict: accepted or rejected. An incomplete verdict records no outcome, so it is None."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.derived_verdict import DerivedAccepted, DerivedRejected
from nwcore.review.outcome import Outcome


if TYPE_CHECKING:
    from nwcore.review.derived_verdict import DerivedVerdict


def verdict_outcome(verdict: DerivedVerdict) -> Outcome | None:
    if isinstance(verdict, DerivedAccepted):
        return Outcome.ACCEPTED
    if isinstance(verdict, DerivedRejected):
        return Outcome.REJECTED
    return None
