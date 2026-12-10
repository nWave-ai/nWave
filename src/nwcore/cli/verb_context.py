"""What one verb call is given: its arguments as typed, the program name its refusals print, the effect ports, the flow file
the tool was built from, and the judge functions of its judges module."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.cli.effect_ports import EffectPorts
    from nwcore.engine.judge_function import JudgeFunction


@dataclass(frozen=True)
class VerbContext:
    tokens: list[str]
    program: tuple[str, ...]
    ports: EffectPorts
    flow_path: str
    judges: Mapping[str, JudgeFunction]
