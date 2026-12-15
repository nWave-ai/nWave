"""The verdict a review's answers derive (ADR-CORE-004 A4, A27): accepted, rejected or incomplete. The sum type and its three
variants stay in this one file, as the layout rule requires. derive_verdict decides which variant applies; nothing chooses it.

Accepted carries the binding answers that are yes, with their locators, which is the good-enough statement, the advisory
no ids that become notes, the unverified ids and the form fixes. Rejected carries the ids that block, in question order, the
same notes, the unverified ids and the form fixes. Unverified ids are the binding rows answered not-judged with their reason:
the evidence the route requires was absent, which is a third state that reaches the verdict and blocks nothing. Form fixes are
the binding rows answered no with the kind form-report: a form or report is wrong and the behaviour is not, so the no blocks
nothing and no round is counted for it; each one names the place to fix, and the fix is checked narrowly before the step
closes. Incomplete carries only the asked ids with no answer; it counts no round.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.review_answer import ReviewAnswer


@dataclass(frozen=True)
class DerivedAccepted:
    satisfied: tuple[ReviewAnswer, ...]
    notes: tuple[str, ...]
    unverified: tuple[str, ...] = ()
    form_fixes: tuple[ReviewAnswer, ...] = ()


@dataclass(frozen=True)
class DerivedRejected:
    ids: tuple[str, ...]
    notes: tuple[str, ...]
    unverified: tuple[str, ...] = ()
    form_fixes: tuple[ReviewAnswer, ...] = ()


@dataclass(frozen=True)
class DerivedIncomplete:
    missing: tuple[str, ...]


DerivedVerdict = DerivedAccepted | DerivedRejected | DerivedIncomplete
