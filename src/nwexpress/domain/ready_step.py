"""The step `nwexpress next` names for a ready run, and the stale lines that follow the step's text."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReadyStep:
    step_id: str
    stale: tuple[str, ...]
