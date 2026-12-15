"""The class decision a reviewer bundle needs at the review round limit, as a pure function of the rounds.

The rule is nwcore's (nwcore.review.class_decision). This module only applies it to one bundle: given the reviewed
commits of the subject, the round limit, the commit the bundle is for and the decision the caller supplied, it says
whether the bundle is refused for want of a decision, or what line the bundle carries.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built
from nwcore.review.class_decision import ClassDecision
from nwcore.review.class_decision_words import class_decision_words


if TYPE_CHECKING:
    from nwcore.review.review_rounds import ReviewRounds


def is_new_candidate(entries, commit: str) -> bool:
    """A candidate is new when no reviewed commit of the subject is it: a commit already judged is the same candidate."""
    return all(entry.candidate != commit for entry in entries)


def class_decision_line(
    rounds: ReviewRounds, new: bool, decision: str | None, required: bool
):
    """Built(line) with the line the bundle prints, or None when it prints nothing; Refused when a decision is missing.

    Nothing is asked of a candidate already judged, and nothing is printed for it. Below the limit nothing is asked and
    a given decision is not printed, so the bundle before the limit is the same with or without one.
    """
    if not (new and rounds.at_limit):
        return Built(None)
    if ClassDecision.asked(rounds.count, rounds.limit, required, new):
        problems = ClassDecision.problems(decision)
        if problems:
            return checked(None, (_refusal(rounds, problems),))
    text = "" if decision is None else decision.strip()
    return Built(f"class decision: {text}" if text else None)


def _refusal(rounds: ReviewRounds, problems: list[str]) -> Defect:
    what, why = class_decision_words(
        rounds,
        problems,
        subject="candidate",
        reader_place="in the bundle.",
        lead="After",
    )
    return Defect(
        f"ClassDecisionMissing: {what}",
        why,
        "State the decision and build the bundle again with --class-decision "
        "'<the class of the finding that keeps returning, and what makes its next instance impossible by construction, "
        "or the decision to split the goal>'.",
    )
