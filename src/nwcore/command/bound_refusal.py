"""The refusal of a declared time bound: the problem, and the declared value as it was given."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.command.bound_problem import BoundProblem


@dataclass(frozen=True)
class BoundRefusal:
    problem: BoundProblem
    seconds: object
