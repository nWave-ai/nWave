"""The judges of a declared command: the report judge and the outcome judge, each a pure function over the facts of a run.

The report judge refuses, in order, a run stopped at its bound, a missing report (which carries the reason the run gave for having no exit, when it gave one), an unreadable report and a report with no
test; a command with no declared report is not judged here. The outcome judge gives the superseded verdict when the
implementation is recorded and an expect fail run exits 0, and otherwise refuses, in order, a run stopped at its bound,
a run that could not start, an expect pass run that exits non-zero, and an expect fail run that exits 0.
Neither judge reads anything but its facts, through Facts.value, and neither builds a message: each verdict is its kind and its parts.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.checks.command_verdict import CommandVerdict
from nwcore.checks.command_verdict_kind import CommandVerdictKind
from nwcore.checks.report_state import ReportState


if TYPE_CHECKING:
    from nwcore.checks.facts import Facts


def judge_report(facts: Facts) -> CommandVerdict | None:
    if not facts.value("report_declared"):
        return None
    timed_out = facts.value("timed_out_after")
    if timed_out is not None:
        return CommandVerdict(CommandVerdictKind.TIMED_OUT, seconds=timed_out)
    state = facts.value("report_state")
    if state == ReportState.NONE:
        return CommandVerdict(
            CommandVerdictKind.NO_REPORT,
            exit_code=facts.value("exit_code"),
            reason=str(facts.value("problem") or ""),
        )
    if state == ReportState.UNREADABLE:
        return CommandVerdict(
            CommandVerdictKind.UNREADABLE_REPORT,
            reason=facts.value("report_reason"),
        )
    if facts.value("report_tests") == 0:
        return CommandVerdict(CommandVerdictKind.NO_TESTS)
    return None


def judge_outcome(
    facts: Facts, expect: str | None, implemented: bool
) -> CommandVerdict:
    exit_code = facts.value("exit_code")
    if implemented and expect == "fail" and exit_code == 0:
        return CommandVerdict(CommandVerdictKind.SUPERSEDED, exit_code=0)
    timed_out = facts.value("timed_out_after")
    if timed_out is not None:
        return CommandVerdict(CommandVerdictKind.TIMED_OUT, seconds=timed_out)
    problem = facts.value("problem")
    if problem is not None:
        return CommandVerdict(CommandVerdictKind.NOT_FINISHED, reason=problem)
    if expect == "pass" and exit_code != 0:
        return CommandVerdict(CommandVerdictKind.EXIT_NOT_PASS, exit_code=exit_code)
    if expect == "fail" and exit_code == 0:
        return CommandVerdict(CommandVerdictKind.PASSED_NOT_FAIL, exit_code=0)
    return CommandVerdict(CommandVerdictKind.ACCEPTED)
