"""The refusal of a record that a judge refused: each finding with the declared judge row that reported it, in check order.

A value only. Its WHAT, WHY and HOW are words, and the caller that prints them (nwcore.cli) builds them from these parts. The
judge row and the finding are typed Any here, so the engine imports no mode module (the mode shadow law).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class JudgedRefusal:
    found: tuple[tuple[Any, Any], ...]
