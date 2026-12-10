"""The lines the workspace verbs `next` and `status` share: the size line, the awaiting line and the stale line.

Each line is decided from values and returned as its text; the shell prints it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application import review_lines


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.handoff import Pause, RecordedStep
    from nwcore.mode import Mode
    from nwcore.mode.size_declaration import SizeDeclaration
    from nwexpress.application.how_line import HowLine


def size_line(declaration: SizeDeclaration | None) -> str:
    if declaration is None:
        return "size: not declared"
    return f"size: {declaration.describe()}"


def awaiting_line(pause: Pause, how: HowLine) -> str:
    answer = how.command(
        "answer",
        *how.run_args(),
        "--author",
        "<the person's id>",
        "--text",
        "<the answer>",
    )
    return f"awaiting person after '{pause.after_step}': {pause.question} Answer with: {answer}"


def stale_line_of(workflow: Mode, records: Sequence[RecordedStep]) -> str | None:
    """The line that names the stale steps of the run's journal, None when no step is stale."""
    from nwcore.handoff import HandoffView

    return review_lines.stale_line(HandoffView.fold(workflow, None, records).stale())
