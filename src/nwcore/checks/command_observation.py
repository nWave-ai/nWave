"""What the probe observed for one command: the run, the report read when the command declares one, and the facts the judges read."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar


if TYPE_CHECKING:
    from nwcore.checks.command_run import CommandRun
    from nwcore.checks.facts import Facts
    from nwcore.checks.report_read import ReportRead


R = TypeVar("R")


@dataclass(frozen=True)
class CommandObservation(Generic[R]):
    run: CommandRun
    read: ReportRead[R] | None
    facts: Facts
