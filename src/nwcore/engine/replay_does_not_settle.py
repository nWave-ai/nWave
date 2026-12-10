"""The refusal of a replay batch that is still stale after its bound: each replayed record left a step stale. The engine
states the fact; the caller words it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayDoesNotSettle:
    pass
