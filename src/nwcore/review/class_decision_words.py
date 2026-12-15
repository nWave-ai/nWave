"""The WHAT and WHY of the refusal a new candidate gets at the review limit without a class decision.

The rule (when a decision is asked, and what a text must hold) is nwcore's, in class_decision. The words that name the
unit a tool refuses (a candidate or a packet), the place where its reviewer reads the decision, and how the WHY opens are
the tool's labels: each tool passes them in. The HOW line names the tool's own command, so it stays with the tool.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.review_rounds import ReviewRounds


def class_decision_words(
    rounds: ReviewRounds,
    problems: list[str],
    *,
    subject: str,
    reader_place: str,
    lead: str,
) -> tuple[str, str]:
    """(WHAT, WHY) for a subject that needs a class decision at the review limit.

    subject names the refused unit (candidate or packet), reader_place is the words after "reads that decision" with the
    sentence's full stop when the tool writes one (for example "in the bundle."), and lead is the WHY's opening word in the tool's case.
    """
    what = (
        f"the review is at its limit ({rounds.count} of {rounds.limit}, {rounds.source}) "
        f"and a new {subject} needs a class decision: {'; '.join(problems)}"
    )
    why = (
        f"{lead} the limit another patch of the same finding is not the next step: the finding returns to its owner "
        "with a decision on its class (what makes the next instance impossible by construction) or with the decision "
        f"to split the goal, and the reviewer of the next candidate reads that decision {reader_place}"
    )
    return what, why
