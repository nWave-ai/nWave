"""The judge owner that runs the judges the flow declares: the engine runs each declared judge, each id resolved through the
mapping, after the caller's check and before the append. A declared judge the mapping does not hold refuses the record."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.engine.judge_function import JudgeFunction


@dataclass(frozen=True)
class RunDeclaredJudges:
    judges: Mapping[str, JudgeFunction]
