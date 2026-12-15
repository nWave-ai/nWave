"""A shell operator found in a command value: its text as written and the position where it starts."""

from __future__ import annotations

from dataclasses import dataclass


EXPANSION_OPERATORS = frozenset("$`")


@dataclass(frozen=True)
class ShellOperator:
    text: str
    position: int

    @property
    def expands(self) -> bool:
        return self.text in EXPANSION_OPERATORS
