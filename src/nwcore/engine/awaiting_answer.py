"""The refusal of a record while the person has not answered the pause after a step."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AwaitingAnswer:
    step_id: str
    after_step: str
