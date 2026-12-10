"""The shape one declared field of a step takes: its name, whether it repeats, and its item bounds."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FieldDeclaration:
    name: str
    repeated: bool
    required: bool
    min_items: int = 0
    max_items: int | None = None

    def __post_init__(self) -> None:
        if not self.name or any(character.isspace() for character in self.name):
            raise ValueError(f"field name '{self.name}' must be one non-empty word")
        if self.min_items < 0:
            raise ValueError(f"field '{self.name}': min_items cannot be negative")
        if self.max_items is not None and self.max_items < max(self.min_items, 1):
            raise ValueError(
                f"field '{self.name}': max_items must be at least 1 and at least min_items"
            )
