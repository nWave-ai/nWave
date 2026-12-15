"""A record as the view reads it: the only thing the fold needs from a record is the name of its step."""

from __future__ import annotations

from typing import Protocol


class RecordedStep(Protocol):
    @property
    def step(self) -> str: ...
