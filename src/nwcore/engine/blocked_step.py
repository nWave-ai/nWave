"""The refusal of a step whose needs are not recorded yet: the unmet needs and the step's help."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BlockedStep:
    step_id: str
    help: str
    unmet: tuple[str, ...]
