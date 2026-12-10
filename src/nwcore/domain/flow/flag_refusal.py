"""One provided flag a recipe does not admit: its name, and whether the caller gathers the flag itself, so no refusal is worded."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FlagRefusal:
    name: str
    gathered: bool
