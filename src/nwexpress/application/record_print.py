"""The printed words of the record and replay verbs: the stale steps, the steps a replay holds and the next step block.
The shell prints them; the decisions behind them come from the nwcore engine and the handoff.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.engine.next_report import next_words
from nwexpress.application import review_lines
from nwexpress.application.next_block import next_block


if TYPE_CHECKING:
    from nwcore.engine.recorded import Recorded
    from nwcore.mode import StepSpec
    from nwexpress.application.how_line import HowLine
    from nwexpress.infrastructure.workspace import Workspace


class _LineWording:
    """The one-line next-step text of a record: the next step with its title, the completed run, or the steps still waited on."""

    def __init__(self, next_step: StepSpec | None) -> None:
        self._titles: dict[str, str] = (
            {} if next_step is None else {next_step.id: next_step.title}
        )

    def ready(self, step_id: str) -> tuple[str, ...]:
        return (f"next: {step_id} - {self._titles[step_id]}",)

    def complete(self) -> tuple[str, ...]:
        return ("next: all steps recorded",)

    def waiting(self, remaining: tuple[str, ...]) -> tuple[str, ...]:
        return (f"next: none ready; waiting on {', '.join(remaining)}",)


def print_held(held: tuple[str, ...]) -> None:
    """The stale steps a replay leaves alone: a verdict, and what relies on one."""
    if held:
        print(f"not replayed ({review_lines.VERDICT_STEP_NOTE}): {', '.join(held)}")


def print_stale_names(stale: tuple[str, ...]) -> None:
    line = review_lines.stale_line(stale)
    if line is not None:
        print(line)


def print_next(result: Recorded, workspace: Workspace, how: HowLine) -> None:
    for line in next_words(
        _step_id(result.next_step),
        result.remaining,
        _LineWording(result.next_step),
    ):
        print(line)
    print_block(result.next_step, result.remaining, workspace, how)


def print_block(
    next_step: StepSpec | None,
    remaining: tuple[str, ...],
    workspace: Workspace,
    how: HowLine,
) -> None:
    command = how.command("next", *how.run_args())
    for line in next_block(_step_id(next_step), remaining, command):
        print(line)


def _step_id(step: StepSpec | None) -> str | None:
    return None if step is None else step.id
