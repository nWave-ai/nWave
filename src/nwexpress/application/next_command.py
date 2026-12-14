"""The decision of `nwexpress next`: the lines it prints for the state of a run, and the warning for a workspace made before the
kit existed. The decision is pure: it reads nothing and calls no function that does.

The state comes in as one value the shell read (`NextFacts`). The decision answers with the lines to print, or, for a ready
step, with the step's identity and the stale lines (`NextDecision`); the shell then reads the request's sentences and the skill
folder, in that order, and prints the step's text.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application.workspace_lines import awaiting_line, stale_line_of
from nwexpress.domain import review_gate
from nwexpress.domain.kit import UnknownKit
from nwexpress.domain.next_decision import NextDecision
from nwexpress.domain.ready_step import ReadyStep


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.domain.sizes.size import Size
    from nwcore.domain.sizes.size_rules import SizeRules
    from nwcore.handoff import RecordedStep
    from nwcore.mode import Mode
    from nwexpress.application.how_line import HowLine
    from nwexpress.domain.kit import KitState
    from nwexpress.domain.next_facts import NextFacts


def kit_warning(kit: KitState) -> str | None:
    """The warning for a workspace created before the kit existed; None when its kit is recorded."""
    if not isinstance(kit, UnknownKit):
        return None
    return (
        f"WARNING: {kit.describe()}: this workspace was created before the kit existed; its skill paths are not a fixed copy. "
        "Create a new workspace with init to fix the kit."
    )


def next_decision(facts: NextFacts, how: HowLine) -> NextDecision:
    from nwcore.engine.next_report import next_report
    from nwcore.engine.run_kind import RunKind

    workflow, records = facts.workflow, facts.records
    report = next_report(
        workflow, facts.size, records, facts.answers, facts.interactive
    )
    if report.kind is RunKind.AWAITING:
        return NextDecision((awaiting_line(report.pause, how),), None)
    if report.kind is RunKind.READY:
        return NextDecision((), ReadyStep(report.step_id, _stale(workflow, records)))
    if report.kind is RunKind.COMPLETE:
        return NextDecision(("all steps recorded", *_stale(workflow, records)), None)
    waiting = ", ".join(
        f"{status.step_id} ({status.label})" for status in report.waiting
    )
    return NextDecision(
        (f"no step is ready; waiting on: {waiting}", *_stale(workflow, records)),
        None,
    )


def _stale(workflow: Mode, records: Sequence[RecordedStep]) -> tuple[str, ...]:
    line = stale_line_of(workflow, records)
    return () if line is None else (line,)


def review_cycle_line(
    step_id: str,
    size: Size | None,
    rules: SizeRules,
    how: HowLine,
    *,
    review_holds: bool,
) -> str | None:
    """The line `next` prints under a step the independent review guards, so the executor learns the cycle before the record is refused.

    None for a step the gate does not guard at this size, and once an accepted verdict holds for the frozen candidate: the review is
    closed, so the step ahead is the record itself. The gate is the one that refuses the record, asked the same questions.
    """
    if review_holds or not review_gate.applies(step_id, size, rules):
        return None
    return (
        "before this record: the independent review must hold for the candidate on disk. An accepted review of the frozen candidate "
        "may still hold for a change that is prose only or a fix of the cited form findings; the record decides whether it does. Otherwise commit "
        f"the change, print the review packet with {how.command('packet', '--kind', 'review', *how.run_args())}, have the independent "
        "reviewer answer it and close it with review close; this record is refused until a verdict holds for that candidate."
    )
