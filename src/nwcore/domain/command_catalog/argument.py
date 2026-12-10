"""One argument of a command: the flag as typed and the meaning printed beside it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Argument:
    flag: str
    meaning: str
