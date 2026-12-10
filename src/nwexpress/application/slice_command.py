"""The decisions of the slice verb of nwexpress and the slice lines the status prints.

`slice plan` records the slices a request lists under '## Slices' or 'Slices:'. A request with one slice, or none, records nothing: its
delivery reads as it always did. `status` prints 'slice 1 of n: <title> (state)' for a delivery that declares a plan. Every
refusal says WHAT, WHY and HOW, and decides before anything is written.

The decisions are pure: they take the facts the shell read (the recorded plan, the observed candidate, the review log, the
derived verdict) and return the plan to write and the lines to print, or refuse. The reads and writes live in
nwexpress.infrastructure.slice_verb and in the status shell.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application import slice_review
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.request_slices import (
    SlicesInvalid,
    SlicesMissing,
    declared_slices,
)
from nwexpress.domain.slice_plan import SlicePlan
from nwexpress.domain.unreadable_candidate import Unreadable


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.identity.identity import Identity
    from nwcore.review.review_log import ReviewLog


PLAN_COMMAND = "nwexpress slice plan --request <request.md>"
NEXT_COMMAND = "nwexpress slice next"


def require_request(request_file: str | None) -> str:
    """The request file the plan reads; refuses before any read or lock when none was named."""
    if not request_file:
        raise Refusal(
            what="MissingFact: slice plan names no request file",
            why="the slices of a delivery are read from the '## Slices' section of its request",
            how=PLAN_COMMAND,
            refusal_id=RefusalId.MISSING_FACT,
        )
    return request_file


def plan_decision(
    request_file: str | None,
    titles: tuple[str, ...] | None,
    recorded: SlicePlan | None,
) -> tuple[SlicePlan | None, tuple[str, ...]]:
    """The plan to write (None when none is written) and the lines to print, for the slices the request declares.

    `titles` is the request's declared slices, read and checked by plan_titles; it is None when no request file was named.
    """
    if not request_file or titles is None:
        raise Refusal(
            what="MissingFact: slice plan names no request file",
            why="the slices of a delivery are read from the '## Slices' section of its request",
            how=PLAN_COMMAND,
            refusal_id=RefusalId.MISSING_FACT,
        )
    if recorded is not None:
        if recorded.titles == titles:
            return None, (f"slice plan already recorded: {recorded.count} slices",)
        raise Refusal(
            what=f"AlreadyExists: the delivery already holds a slice plan of {recorded.count} slices with other titles",
            why="the slices are declared once: a plan changed after the delivery started would make the status and the review name slices the request no longer declares",
            how=PLAN_COMMAND + " with the request the plan holds",
            refusal_id=RefusalId.ALREADY_EXISTS,
        )
    if len(titles) < 2:
        return None, (
            "one slice declared: the delivery runs as one slice; no slice plan is written",
        )
    plan = SlicePlan.of(titles)
    return plan, (
        f"slice plan recorded: {plan.count} slices",
        f"slice 1 of {plan.count}: {plan.title}",
    )


def plan_titles(request_text: str) -> tuple[str, ...]:
    """The slice titles a request declares; refuses a request whose '## Slices' section is missing or invalid."""
    try:
        return declared_slices(request_text)
    except SlicesMissing:
        raise Refusal(
            what="MissingFact: the request has no '## Slices' or 'Slices:' section that lists its slices",
            why="the slices of a delivery are declared in the request; without them the delivery cannot be split and runs as one slice",
            how="add a '## Slices' or 'Slices:' section with one numbered line per slice (1. ..., 2. ...), then run "
            + PLAN_COMMAND,
            refusal_id=RefusalId.MISSING_FACT,
        ) from None
    except SlicesInvalid as error:
        raise Refusal(
            what=f"PartInvalid: the '## Slices' section of the request is invalid: {error}",
            why="a slice the plan cannot number is a slice the reviewer would never be asked to judge",
            how="number the slices 1, 2, ... n in order, one per line, then run "
            + PLAN_COMMAND,
            refusal_id=RefusalId.PART_INVALID,
        ) from None


def size_slice_refusal(size: Size, titles: tuple[str, ...]) -> Refusal | None:
    """The refusal of a size S request that lists several slices; None when the size and the slices agree."""
    if str(size) == "S" and len(titles) > 1:
        return Refusal(
            what=f"PolicyRefused: size S declares one slice and the request lists {len(titles)}",
            why="a size S change is one slice; a delivery that is split into several slices is declared with size M or L",
            how="declare --size M with --why '<one sentence>' and --request <request.md>, or remove the extra slices from the request",
            refusal_id=RefusalId.POLICY_REFUSED,
        )
    return None


def advance_target(plan: SlicePlan | None) -> SlicePlan:
    """The plan of a delivery that has a slice to advance from; refuses first when it has none or the slice is the last.

    The shell calls this before it reads the candidate or the review log, so these refusals are never replaced by a read.
    """
    if plan is None:
        raise Refusal(
            what="MissingFact: the delivery has no slice plan; it has one slice",
            why="slice next advances a delivery that declares several slices, and a delivery of one slice has none to advance to",
            how=PLAN_COMMAND,
            refusal_id=RefusalId.MISSING_FACT,
        )
    if not plan.can_advance:
        raise Refusal(
            what=f"PolicyRefused: slice {plan.current} of {plan.count} is the last slice; no slice follows it",
            why="the last slice is reviewed and handed off like any delivery; there is no slice after it to start",
            how="record the steps and the handoff of the last slice; there is no slice next to run",
            refusal_id=RefusalId.POLICY_REFUSED,
        )
    return plan


def readable_identity(observed: Identity | Unreadable) -> Identity:
    """The identity of the candidate checked out now; refuses when it cannot be read."""
    if isinstance(observed, Unreadable):
        raise Refusal(
            what=f"InputUnreadable: the current candidate cannot be read: {observed.reason}",
            why="slice next accepts the slice at the candidate checked out now, so it must be readable",
            how=f"run from the project directory: nwexpress {NEXT_COMMAND} --repo-root <project directory>",
            refusal_id=RefusalId.INPUT_UNREADABLE,
        )
    return observed


def next_decision(
    plan: SlicePlan,
    observed: Identity,
    log: ReviewLog,
    derives: bool,
    per_slice: bool,
) -> tuple[SlicePlan, tuple[str, ...]]:
    """The plan once the slice in force is advanced at the observed candidate, and the lines to print.

    per_slice is whether the size is reviewed per slice (review.slice_sizes): then the slice must hold an accepted verdict for
    that candidate, and the refusal says so. At any other size the delivery is reviewed on the delivery at the handoff, so the
    slice advances without a verdict and the lines say it advanced unreviewed. The shell has already run advance_target and
    readable_identity. Nothing is written before this returns.
    """
    if per_slice and not slice_review.is_accepted(plan, log, observed, derives):
        raise Refusal(
            what=f"PolicyRefused: slice {plan.current} of {plan.count} has no accepted verdict for the current candidate {observed.text}",
            why="the next slice starts only from a candidate the reviewer accepted: the recorded accepted close must name this candidate, and the answers must still derive it",
            how=f"nwexpress packet --kind review, answer each question, close with nwexpress review close --candidate {observed.text}; then {NEXT_COMMAND}",
            refusal_id=RefusalId.POLICY_REFUSED,
        )
    advanced = plan.accept(observed)
    verdict = (
        "accepted"
        if per_slice
        else "advanced unreviewed; the delivery is reviewed on the delivery"
    )
    return advanced, (
        f"slice {plan.current} of {plan.count} {verdict} at {observed.text}",
        f"slice {advanced.current} of {advanced.count}: {advanced.title} (not in review)",
    )


def status_lines(
    plan: SlicePlan | None,
    log: ReviewLog,
    identity: Identity | None,
    derives: bool,
) -> tuple[str, ...]:
    """The slice lines the status prints for a delivery with a slice plan; () for a delivery that declares none.

    The current slice comes first, as it always has, with its state read from the recorded verdict for the candidate checked
    out now (slice_review.state_word). The other declared slices follow in request order: an earlier slice is accepted, a
    later one is not started.
    """
    if plan is None:
        return ()
    state = slice_review.state_word(plan, log, identity, derives)
    return plan.listing(state)


PROPOSAL_LINE = (
    "propose slices: this change is {size}; name the thin slices in the request"
)
PROPOSAL_HOW = (
    "  how: add a '## Slices' or 'Slices:' section with one numbered line per slice, then run: "
    "nwexpress work set --size {size} --why '<one sentence>' --request <request.md>"
)


def proposal_lines(size: Size | None, request_text: str) -> tuple[str, ...]:
    """The proposal a size M or L request with no slices section is given before the executor starts; () otherwise.

    The tool never splits a request itself: it names the step by which the root declares the slices.
    """
    if size is None or str(size) not in ("M", "L"):
        return ()
    try:
        declared_slices(request_text)
    except SlicesMissing:
        return (PROPOSAL_LINE.format(size=size), PROPOSAL_HOW.format(size=size))
    except SlicesInvalid:
        return ()
    return ()
