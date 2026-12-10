"""The next state when every due step is recorded and no pause awaits an answer: the run is complete."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Complete:
    pass
