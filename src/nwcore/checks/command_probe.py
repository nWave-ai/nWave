"""The probe of one declared command: it removes the declared report, runs the command within its bound, reads the report, and returns what it saw."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar

from nwcore.checks.command_facts import command_facts
from nwcore.checks.command_observation import CommandObservation


if TYPE_CHECKING:
    from nwcore.checks.command_runner import CommandRunner
    from nwcore.checks.command_spec import CommandSpec
    from nwcore.checks.report_files import ReportFiles


R = TypeVar("R")


@dataclass(frozen=True)
class CommandProbe(Generic[R]):
    runner: CommandRunner
    reports: ReportFiles[R]

    def observe(self, root: str, spec: CommandSpec) -> CommandObservation[R]:
        if spec.report is not None:
            self.reports.remove(root, spec.report)
        run = self.runner.run(spec.argv, root, timeout_s=spec.bound)
        declared = spec.report is not None
        read = None
        if spec.report is not None and run.timed_out_after is None:
            read = self.reports.read(root, spec.report)
        return CommandObservation(
            run=run, read=read, facts=command_facts(run, read, declared)
        )
