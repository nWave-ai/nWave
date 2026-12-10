"""The judges of a step: each check the flow declares for the step, in check order, run on the step's admitted values.

Pure: the mode, the step, the admitted values and the judge functions go in, the findings with their declared judge rows come
out. The judge functions are the mapping the caller holds; a check that names a judge the mapping does not hold is a
programming error, and it raises, because the flow and the judges module are compared before any record. The mode and the
step are typed Any here so the engine's judge run imports no mode module (the mode shadow law).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.engine.step_values import StepValues


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.engine.judge_function import JudgeFunction


def run_judges(
    mode: Any,
    step: Any,
    admitted: Mapping[str, Any],
    judges: Mapping[str, JudgeFunction],
) -> tuple[tuple[Any, Any], ...]:
    checks = mode.checks_of(step.id)
    if not checks:
        return ()
    values = StepValues(admitted)
    return tuple(
        (mode.judge(check.judge), finding)
        for check in checks
        for finding in judges[check.judge](values)
    )
