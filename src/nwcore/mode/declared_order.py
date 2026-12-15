"""The declared order of a workflow: the file order made consistent with needs.

At each point the first step, in file order, whose needs are all placed is placed next. This is the order the legacy
Schema gives, so independent steps keep the order they were written in, and a step never precedes what it needs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.mode.step_spec import StepSpec


def declared_order(steps: tuple[StepSpec, ...]) -> tuple[StepSpec, ...]:
    placed: tuple[StepSpec, ...] = ()
    pending = steps
    while pending:
        placed_ids = {step.id for step in placed}
        ready = next(step for step in pending if set(step.needs) <= placed_ids)
        placed += (ready,)
        pending = tuple(step for step in pending if step is not ready)
    return placed
