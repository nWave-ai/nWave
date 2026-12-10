"""The help verb of the record command, as plain data: which answer the command gives for the directory and the tokens it
is given, and for a step, the step it names.

Nothing is read here. The shell reads the environment, the workspace folder and the workflow file, and passes them in as
values; the shell takes the step's projection and prints the report. This module holds no wording.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.engine.help_kind import HelpKind


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.mode import Mode, StepSpec


@dataclass(frozen=True)
class HelpReport:
    kind: HelpKind
    ids: tuple[str, ...] = ()
    step_id: str | None = None
    step: StepSpec | None = None


def help_report(
    mode: Mode | None,
    directory_given: bool,
    initialised: bool,
    tokens: Sequence[str],
) -> HelpReport:
    """The answer for one call. The mode is read by the shell only when a directory is given and it is initialised."""
    if not directory_given:
        return HelpReport(HelpKind.NO_DIRECTORY)
    if not initialised or mode is None:
        return HelpReport(HelpKind.NOT_INITIALISED)
    step_id = tokens[0] if tokens and not tokens[0].startswith("-") else None
    if step_id is None:
        return HelpReport(HelpKind.STEP_LIST, ids=mode.ids)
    step = mode.find(step_id)
    if step is None:
        return HelpReport(HelpKind.UNKNOWN_STEP, ids=mode.ids, step_id=step_id)
    return HelpReport(HelpKind.STEP, step=step, step_id=step.id)
