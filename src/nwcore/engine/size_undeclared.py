"""The refusal of a record in a sized workflow before a size is declared."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SizeUndeclared:
    step_id: str
