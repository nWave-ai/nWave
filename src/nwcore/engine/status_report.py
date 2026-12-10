"""The status verb of the engine: one status per due step, the steps the declared size skips, and the question the person
must answer now. Pure over the mode, the declared size, the records, the answers and the interactive flag.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.handoff import HandoffView


if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from nwcore.handoff import Pause, PauseAnswer, RecordedStep, StepStatus
    from nwcore.mode import Mode, Size


@dataclass(frozen=True)
class StatusReport:
    """One status per due step in declared order, the steps the declared size skips in declared order, and the question
    the person must answer now, if any."""

    statuses: tuple[StepStatus, ...]
    not_due: tuple[str, ...]
    pause: Pause | None


def status_report(
    mode: Mode,
    size: Size | None,
    records: Iterable[RecordedStep],
    answers: Sequence[PauseAnswer],
    interactive: bool,
) -> StatusReport:
    view = HandoffView.fold(mode, size, records)
    due = set(view.due())
    return StatusReport(
        statuses=view.statuses(),
        not_due=tuple(step_id for step_id in mode.ids if step_id not in due),
        pause=view.pending_pause(answers, interactive),
    )
