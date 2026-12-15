"""What the command pair returns: the command that ran last, its observation, the primary's problem, and the verdicts as parts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar


if TYPE_CHECKING:
    from nwcore.checks.command_observation import CommandObservation
    from nwcore.checks.command_spec import CommandSpec
    from nwcore.checks.command_verdict import CommandVerdict


R = TypeVar("R")


@dataclass(frozen=True)
class CommandPairResult(Generic[R]):
    command: CommandSpec
    observation: CommandObservation[R]
    primary_problem: str | None
    report_verdict: CommandVerdict | None
    verdict: CommandVerdict | None
