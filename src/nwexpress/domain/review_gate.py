"""The independent-review gate of a closing record: a review must hold for the candidate that is on disk now.

Pure: the review log and the observed candidate identity are passed in. A review holds when the latest packet froze the
observed candidate and the latest verdict for that identity is accepted. A review also holds for a later candidate when the
shell proved, from the two trees, that the change since the accepted one is prose only, or only fixes the form findings the
accepted review named (the caller then passes the frozen identity as the observed one); when it could not prove that, the
refusal says which file defeated the proof and why. A verdict is only ever derived by review close from the answers, so an
accepted verdict already means every asked question was answered yes or was a form finding, which is a fix still to make.
The gate applies to handoff at the sizes reviewed on the delivery, and to the examine step at the sizes examined; both lists
are the size rule the project declares (ADR-CORE-004 Amendment 7). Its refusals
name the packet and the answer commands the owner runs; the shell writes those command lines, which need the workspace.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.review_log import verdict_for


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.domain.sizes.size_rules import SizeRules
    from nwcore.review.not_form_fix_only import NotFormFixOnly
    from nwcore.review.not_prose_only import NotProseOnly
    from nwcore.review.review_log import ReviewLog


def applies(step_id: str, size: Size | None, rules: SizeRules) -> bool:
    """Whether the gate guards this step at this size under the size rule in effect."""
    if step_id == "handoff":
        return rules.reviewed_on_delivery(size)
    if step_id == "examine":
        return rules.examined(size)
    return False


def frozen_without_verdict(log: ReviewLog) -> str | None:
    """The candidate the latest packet froze when no verdict holds for it; None when there is no packet or a verdict holds."""
    frozen = log.latest_packet
    if frozen is None or verdict_for(log, frozen.candidate) is not None:
        return None
    return frozen.candidate


def not_carried_sentence(not_prose: NotProseOnly | NotFormFixOnly) -> str:
    """The WHY clause that tells the executor why the accepted review was not carried over the change: each file and its reason."""
    found = "; ".join(f"{item.subject}: {item.reason}" for item in not_prose.reasons)
    return f"the accepted review was not carried over this change, because it is not proven to be prose only or a fix of the cited form findings ({found}); prose only means Python comments and docstrings no tool reads, and documents under the prose.roots the project declares; a fix of form findings stays within the lines the review cited"


def unreviewed(
    log: ReviewLog,
    observed_identity: str | None,
    derives_accepted: bool,
    not_carried: NotProseOnly | NotFormFixOnly | None = None,
    open_form_fixes: tuple[str, ...] = (),
) -> tuple[str, str] | None:
    """None when an accepted verdict holds for the observed candidate; otherwise the (what, why) of the refusal.

    derives_accepted is what the current answers and danger-floor findings derive for the frozen candidate, computed by the
    application from the same inputs as the close; a recorded accepted close is not enough once they change.
    """
    frozen = log.latest_packet
    if frozen is None:
        return (
            "no packet froze the candidate, so no review holds for it",
            "the independent review judges the candidate the packet froze; without a packet nothing says which candidate was reviewed",
        )
    if observed_identity is None:
        return (
            "the candidate cannot be read, so the review cannot be checked against it",
            "a review holds only for the candidate on disk now, and that candidate could not be identified",
        )
    if frozen.candidate != observed_identity:
        why = "a review holds only for the identity it judged; a changed candidate needs a new packet and a new review"
        return (
            f"the candidate is now {observed_identity}, but the packet froze {frozen.candidate}",
            why
            if not_carried is None
            else f"{why}; {not_carried_sentence(not_carried)}",
        )
    verdict = verdict_for(log, frozen.candidate)
    if verdict is None or verdict.outcome != "accepted":
        return (
            f"no accepted verdict holds for candidate {frozen.candidate}",
            "the independent review is derived from the answers to the questions the packet printed; the step needs an accepted review of this candidate",
        )
    if not derives_accepted:
        return (
            f"the answers and danger-floor findings now derive no accepted review of candidate {frozen.candidate}; the recorded accepted close is superseded",
            "a verdict is derived from the current answers and floors; a later no, not-judged or floor finding changes what they derive, and the step needs a review that derives accepted",
        )
    if open_form_fixes:
        return (
            f"the accepted review of candidate {frozen.candidate} still has form findings to fix: {', '.join(open_form_fixes)}",
            "the reviewer accepted with form findings; they are fixed in this lane and checked narrowly, with no new review round, and the candidate on disk is still the one that holds them",
        )
    return None
