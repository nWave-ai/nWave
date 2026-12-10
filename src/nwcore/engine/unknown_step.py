"""The refusal of a step id the workflow does not declare."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnknownStep:
    step_id: str
