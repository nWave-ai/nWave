"""The decision of `nwexpress status`: the lines its mode, step, not-due, answer and review parts print.

The decisions are pure: they read nothing and call no function that does. The shell reads the values, performs the one read the
refactor label may need (the currency of the named refactor commits) only when `currency_names` names one, and prints each line
in the order the verb always had.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application import refactor_currency, review_lines, rework


if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Any

    from nwcore.handoff import PauseAnswer, StepStatus
    from nwcore.mode import Size
    from nwcore.review.question_list import QuestionList
    from nwexpress.domain.review import ReviewLog


def mode_line(recorded: str | None) -> str:
    return f"mode: {recorded if recorded else 'not set'}"


def step_line(status: StepStatus, label: str) -> str:
    return f"{status.step_id:<14} revisions={status.revisions} {label}"


def currency_names(status: StepStatus, records: Sequence[Any]) -> list[str] | None:
    """The refactor commits whose currency the status label of this step must read, or None when the label is the step's own.
    Only the refactor step with revisions reads its currency, and only when a refactor record names commits."""
    names = refactor_currency.named_refactor_commits(records)
    if (
        status.step_id != refactor_currency.REFACTOR_STEP
        or not status.revisions
        or names is None
    ):
        return None
    return names


def not_due_line(size: Size | None, not_due: Sequence[str]) -> str:
    return f"not due for size {size}: {', '.join(not_due)}"


def answer_line(answer: PauseAnswer) -> str:
    return f"answer after '{answer.after_step}' by {answer.author}: {answer.text}"


def review_status_lines(
    log: ReviewLog,
    size: Size | None,
    lists: tuple[QuestionList, ...],
    production: bool | None,
) -> tuple[str, ...]:
    derives = rework.derives_accepted(
        log,
        None if size is None else str(size),
        lists,
        production=production,
    )
    return review_lines.status_lines(log, derives)
