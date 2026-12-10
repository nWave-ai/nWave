"""The observed result of a command run: the run, its output tail and, when the run declares a report, that report's outcome.

The caller states the tail length and the number of slowest testcases it keeps; the value holds no limit of its own.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from nwcore.checks import CommandRun
from nwcore.junit.no_report import NoReport
from nwcore.junit.read_report import ReadReport
from nwcore.junit.test_run import TestRun


if TYPE_CHECKING:
    from nwcore.junit.report_outcome import ReportOutcome


@dataclass(frozen=True)
class CommandOutcome(CommandRun):
    output_tail: tuple[str, ...] = ()
    report: ReportOutcome = field(default_factory=NoReport)

    @classmethod
    def of(
        cls, run: CommandRun, report: ReportOutcome, tail_lines: int
    ) -> CommandOutcome:
        lines = run.output.splitlines()
        return cls(
            argv=run.argv,
            exit_code=run.exit_code,
            duration_s=run.duration_s,
            output=run.output,
            problem=run.problem,
            timed_out_after=run.timed_out_after,
            output_tail=tuple(lines[max(len(lines) - tail_lines, 0) :]),
            report=report,
        )

    def as_value(self, slowest_kept: int) -> dict[str, Any]:
        value: dict[str, Any] = {
            "argv": list(self.argv),
            "exit_code": self.exit_code,
            "duration_s": round(self.duration_s, 3),
            "output_tail": list(self.output_tail),
        }
        if isinstance(self.report, ReadReport):
            value["tests"] = TestRun.of(self.report.cases, slowest_kept).as_value()
        return value
