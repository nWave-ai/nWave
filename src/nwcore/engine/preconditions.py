"""The refusals a record's preconditions decide, in the order the characterization corpus pins: a repeat, the size, the
awaited answer to a pause, and the unmet needs. The first that holds decides; nothing is decided after it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.engine.awaiting_answer import AwaitingAnswer
from nwcore.engine.blocked_step import BlockedStep
from nwcore.engine.closing_incomplete import ClosingIncomplete
from nwcore.engine.repeated_step import RepeatedStep
from nwcore.engine.size_undeclared import SizeUndeclared
from nwcore.engine.step_not_due import StepNotDue
from nwcore.handoff.handoff_view import HandoffView


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.engine.record_view import RecordView
    from nwcore.mode import Mode, StepSpec


def first_refusal(
    mode: Mode, view: RecordView, step: StepSpec, journal: Journal
) -> object | None:
    if not step.repeat and journal.recorded(step.id):
        return RepeatedStep(step.id, journal.revisions(step.id))
    sized = _size_refusal(mode, view, step, journal)
    if sized is not None:
        return sized
    handoff = HandoffView.fold(mode, view.size, journal.records)
    pause = handoff.pending_pause(view.answers(), view.interactive)
    if pause is not None:
        return AwaitingAnswer(step.id, pause.after_step)
    unmet = handoff.unmet(step.id)
    if unmet:
        return BlockedStep(step.id, step.help, unmet)
    return None


def _size_refusal(
    mode: Mode, view: RecordView, step: StepSpec, journal: Journal
) -> object | None:
    if not mode.sized:
        return None
    size = view.size
    if size is None:
        return SizeUndeclared(step.id)
    if not mode.is_due(step.id, size):
        return StepNotDue(step.id, size, mode.due_ids(size))
    if mode.closing_step(size) != step.id:
        return None
    recorded = frozenset(HandoffView.fold(mode, size, journal.records).counts)
    missing = mode.missing_due(recorded, size, leaving_out=step.id)
    if missing:
        return ClosingIncomplete(step.id, size, missing)
    return None
