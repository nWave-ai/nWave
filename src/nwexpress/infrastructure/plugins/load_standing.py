"""Where a named plugin stands in a project: not named by its lock, locked but out of effect, or in effect."""

from __future__ import annotations

from enum import Enum


class LoadStanding(Enum):
    NOT_LOADED = "not loaded"
    OUT_OF_EFFECT = "out of effect"
    IN_EFFECT = "in effect"
