"""The next verb of the engine: the state of a run as plain data, decided from the mode, the declared size, the records, the
answers and the interactive flag. Nothing is read from a store and nothing is printed; the shell renders the report.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.engine.next_kind import NextKind, next_kind
from nwcore.engine.run_kind import RunKind
from nwcore.handoff import Awaiting, Complete, HandoffView, Ready


if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from nwcore.engine.next_wording import NextWording
    from nwcore.handoff import Pause, PauseAnswer, RecordedStep, StepStatus
    from nwcore.mode import Mode, Size


@dataclass(frozen=True)
class NextReport:
    """The state of the run: the kind, the step it names, the question it awaits, the steps still remaining, and the due
    steps whose status is not ok, in declared order."""

    kind: RunKind
    step_id: str | None
    pause: Pause | None
    remaining: tuple[str, ...]
    waiting: tuple[StepStatus, ...]


def next_report(
    mode: Mode,
    size: Size | None,
    records: Iterable[RecordedStep],
    answers: Sequence[PauseAnswer],
    interactive: bool,
) -> NextReport:
    view = HandoffView.fold(mode, size, records)
    state = view.next_state(answers, interactive)
    waiting = tuple(status for status in view.statuses() if status.label != "ok")
    remaining = view.remaining()
    if isinstance(state, Awaiting):
        return NextReport(RunKind.AWAITING, None, state.pause, remaining, waiting)
    if isinstance(state, Ready):
        return NextReport(RunKind.READY, state.step_id, None, remaining, waiting)
    if isinstance(state, Complete):
        return NextReport(RunKind.COMPLETE, None, None, remaining, waiting)
    return NextReport(RunKind.BLOCKED, None, None, remaining, waiting)


def next_words(
    next_step_id: str | None,
    remaining: tuple[str, ...],
    words: NextWording,
) -> tuple[str, ...]:
    """The lines of the next-step text for a state, worded by the caller. The kind is decided here alone: a ready step
    is worded as ready, a finished run as complete, and any other state as waiting on every remaining step."""
    kind = next_kind(next_step_id, remaining)
    if kind is NextKind.READY and next_step_id is not None:
        return words.ready(next_step_id)
    if kind is NextKind.COMPLETE:
        return words.complete()
    return words.waiting(remaining)
