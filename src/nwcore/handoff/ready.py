"""The next state when a step is due, not recorded, and waits for nothing unrecorded: the run is ready with that step."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Ready:
    step_id: str
