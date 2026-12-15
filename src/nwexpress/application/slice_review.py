"""The review of a later slice: when a slice is accepted, what its packet is judged on, and the refusal of a candidate that
was already accepted.

A slice is accepted when the reviewer's recorded verdict holds for the current candidate identity, and that verdict is
accepted, and the current answers still derive an accepted review. The verdict is nwcore's held check (the one the packet
line reads); the answers are the caller's (rework.derives_accepted), passed in as a fact so this module stays free of the
rework desk. A packet of slice k > 1 is judged on its difference from the candidate slice k-1 was accepted at.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.review.outcome import Outcome
from nwcore.review.review_status import Holds, review_status
from nwexpress.application.review_facts import review_facts
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.commit_id import commit_of
from nwexpress.infrastructure.trunk_changes import changed_files


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.identity.identity import Identity
    from nwcore.review.review_log import ReviewLog
    from nwexpress.domain.slice_plan import SlicePlan


COMMIT_PREFIX = "commit:"


def verdict_accepts(log: ReviewLog, identity: Identity) -> bool:
    """Whether the latest recorded verdict names this identity and is accepted: the held check, then the outcome."""
    status = review_status(review_facts(log, identity))
    return isinstance(status, Holds) and status.verdict.outcome is Outcome.ACCEPTED


def current_packet_candidate(plan: SlicePlan, log: ReviewLog) -> str | None:
    """The candidate the current slice is in review at: the latest packet, unless it is the candidate slice k-1 accepted.

    None when the current slice has no packet of its own yet (a fresh slice, or the accepted candidate of the one before).
    """
    packet = log.latest_packet
    if packet is None:
        return None
    if (
        plan.last_accepted is not None
        and packet.candidate == plan.last_accepted.candidate.text
    ):
        return None
    return packet.candidate


def is_accepted(
    plan: SlicePlan, log: ReviewLog, identity: Identity | None, derives: bool
) -> bool:
    """The current slice is packeted at this identity, a recorded accepted verdict names it, and the answers still derive it."""
    if identity is None or current_packet_candidate(plan, log) != identity.text:
        return False
    return derives and verdict_accepts(log, identity)


def state_word(
    plan: SlicePlan, log: ReviewLog, identity: Identity | None, derives: bool
) -> str:
    """'not in review' without a packet of the current slice; 'accepted' when is_accepted; 'in review' otherwise."""
    if current_packet_candidate(plan, log) is None:
        return "not in review"
    if is_accepted(plan, log, identity, derives):
        return "accepted"
    return "in review"


def require_reviewable_candidate(plan: SlicePlan | None, candidate: str) -> None:
    """The packet of slice k > 1 must freeze a commit that is not the one slice k-1 was accepted at.

    A working-tree candidate has no commit to take a difference from: its uncommitted and untracked changes are not in
    the commit difference, so the packet is refused until the change is committed. A candidate equal to the accepted one
    has nothing new to review.
    """
    if plan is None or plan.current == 1 or plan.last_accepted is None:
        return
    previous = plan.last_accepted
    if not candidate.startswith(COMMIT_PREFIX):
        raise Refusal(
            what=f"PolicyRefused: the candidate {candidate} is not a commit; slice {plan.current} of {plan.count} is reviewed on its difference from commit {previous.candidate.text}, and uncommitted changes have no commit to take that difference from",
            why="the difference of a later slice is the commit range from the accepted candidate to the reviewed one; a working-tree candidate would leave its uncommitted and untracked changes out of the difference",
            how=f"commit the change of slice {plan.current} with git, then run nwexpress packet --kind review again",
            refusal_id=RefusalId.POLICY_REFUSED,
        )
    if candidate == previous.candidate.text:
        raise Refusal(
            what=f"PolicyRefused: the candidate {candidate} is the one slice {previous.slice} of {plan.count} was accepted at; slice {plan.current} has no change to review",
            why="a slice is reviewed on its difference from the candidate the previous slice was accepted at; a packet of that same candidate would judge slice one again",
            how=f"commit the change of slice {plan.current}, then run nwexpress packet --kind review again",
            refusal_id=RefusalId.POLICY_REFUSED,
        )


def difference_lines(
    root: Path, plan: SlicePlan | None, candidate: str
) -> tuple[str, ...]:
    """The paths the committed candidate changes since slice k-1 was accepted; empty for the first slice.

    The packet calls this only after require_reviewable_candidate accepted the candidate, so the candidate is a commit.
    """
    if plan is None or plan.current == 1 or plan.last_accepted is None:
        return ()
    previous = plan.last_accepted.candidate.text
    tip = candidate.removeprefix(COMMIT_PREFIX)
    try:
        base_sha = commit_of(root, previous.removeprefix(COMMIT_PREFIX))
        tip_sha = commit_of(root, tip)
        paths = sorted(changed_files(root, base_sha, tip_sha))
    except GitDiffError as error:
        return (
            f"difference since slice {plan.current - 1}: not readable ({error}); review the whole candidate",
        )
    return (
        f"difference since slice {plan.current - 1} accepted at {previous}: "
        f"{len(paths)} changed path(s) of slice {plan.current} of {plan.count}",
        *(f"  {path}" for path in paths),
        f"review the difference with: git diff {base_sha} {tip_sha}",
    )


def request_for_slice(plan: SlicePlan | None, request: str) -> str:
    """The request a prompt carries: the whole request for slice one, only the slice and the accepted candidate after it."""
    if plan is None or plan.current == 1 or plan.last_accepted is None:
        return request
    return (
        f"Slice {plan.current} of {plan.count}: {plan.title}\n\n"
        f"Slices 1 to {plan.current - 1} are accepted at {plan.last_accepted.candidate.text}. "
        "This slice adds only the sentence above; the review judges its difference from that candidate.\n"
    )


def slices_under_review(plan: SlicePlan | None, per_slice: bool) -> SlicePlan | None:
    """The slice plan the packet and the prompt read: the plan at a size reviewed per slice, None at any other size.

    At a size review.slice_sizes does not name, the delivery is reviewed once on the whole candidate and the whole request
    (ADR-CORE-004 Amendment 7), so the packet names no difference and the prompt carries the whole request. The flag is the
    one slice next reads: SizeRules.reviewed_per_slice(size).
    """
    return plan if per_slice else None
