"""The refusal of a step that does not repeat and is already recorded: its revision is the one recorded."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RepeatedStep:
    step_id: str
    revision: int
