"""Whether a verdict is admitted: only for the candidate a packet froze and the observer now sees, under a policy.

The sum type VerdictAdmission and its three variants stay in this one file, as the owner's layout rule requires. The
defect kind is its own type in verdict_defect.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.review.verdict_defect import VerdictDefect
from nwcore.review.verdict_policy import VerdictPolicy


if TYPE_CHECKING:
    from nwcore.identity.identity import Identity
    from nwcore.review.held_verdict import HeldVerdict
    from nwcore.review.review_facts import ReviewFacts


@dataclass(frozen=True)
class VerdictAdmitted:
    """The verdict is recorded."""


@dataclass(frozen=True)
class VerdictRepeated:
    """The latest verdict is the same verdict: nothing new is recorded."""


@dataclass(frozen=True)
class VerdictRefused:
    """The verdict is refused, with the defect and the identities a caller needs for its wording."""

    defect: VerdictDefect
    named: Identity
    current: Identity
    frozen: Identity | None


VerdictAdmission = VerdictAdmitted | VerdictRepeated | VerdictRefused


def admit_verdict(
    facts: ReviewFacts, verdict: HeldVerdict, policy: VerdictPolicy
) -> VerdictAdmission:
    named = verdict.candidate
    if named not in facts.frozen_ever:
        return VerdictRefused(
            VerdictDefect.NO_PACKET, named, facts.current, facts.frozen
        )
    if facts.frozen != named or facts.current != named:
        return VerdictRefused(
            VerdictDefect.CANDIDATE_CHANGED, named, facts.current, facts.frozen
        )
    if policy is VerdictPolicy.ONE and named in facts.verdicted:
        return VerdictRefused(
            VerdictDefect.ALREADY_HELD, named, facts.current, facts.frozen
        )
    if facts.latest_verdict == verdict:
        return VerdictRepeated()
    return VerdictAdmitted()
