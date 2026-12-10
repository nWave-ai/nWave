"""The declared-command pair: it probes the primary, refuses a report before anything else, falls back when the primary could not start, and judges the outcome.

The fallback is a callable: it is resolved only when the primary could not start and was not stopped at its bound, so a
fallback that is never needed is never looked at, and its bound is checked only when it runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

from nwcore.checks.command_judge import judge_outcome, judge_report
from nwcore.checks.command_pair_result import CommandPairResult


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.checks.command_probe import CommandProbe
    from nwcore.checks.command_spec import CommandSpec


R = TypeVar("R")


def _problem_of(observation) -> str | None:
    if observation.run.timed_out_after is not None:
        return None
    return observation.run.problem


def run_command_pair(
    probe: CommandProbe[R],
    root: str,
    primary: CommandSpec,
    fallback: Callable[[], CommandSpec] | None,
    implemented: bool,
) -> CommandPairResult[R]:
    observed = probe.observe(root, primary)
    report_verdict = judge_report(observed.facts)
    if report_verdict is not None:
        return CommandPairResult(primary, observed, None, report_verdict, None)
    problem = _problem_of(observed)
    if problem is not None and fallback is not None:
        spec = fallback()
        observed = probe.observe(root, spec)
        report_verdict = judge_report(observed.facts)
        if report_verdict is not None:
            return CommandPairResult(spec, observed, problem, report_verdict, None)
        verdict = judge_outcome(observed.facts, spec.expect, implemented)
        return CommandPairResult(spec, observed, problem, None, verdict)
    verdict = judge_outcome(observed.facts, primary.expect, implemented)
    return CommandPairResult(primary, observed, problem, None, verdict)
