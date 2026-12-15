"""The facts a command run gives its judges: the exit, the time bound it stopped at, its problem, and its report state."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.checks.fact_value import FactValue
from nwcore.checks.facts import Facts
from nwcore.checks.report_state import ReportState


if TYPE_CHECKING:
    from nwcore.checks.command_run import CommandRun
    from nwcore.checks.report_read import ReportRead


def command_facts(
    run: CommandRun, read: ReportRead | None, declared: bool | None = None
) -> Facts:
    """The facts of a run; declared says whether the command declares a report, and defaults to whether one was read."""
    is_declared = read is not None if declared is None else declared
    state = ReportState.NONE if read is None else read.state
    return Facts(
        entries=(
            ("exit_code", FactValue(run.exit_code)),
            ("timed_out_after", FactValue(run.timed_out_after)),
            ("problem", FactValue(run.problem)),
            ("report_declared", FactValue(is_declared)),
            ("report_state", FactValue(str(state))),
            ("report_reason", FactValue("" if read is None else read.reason)),
            ("report_tests", FactValue(0 if read is None else read.tests)),
        )
    )
