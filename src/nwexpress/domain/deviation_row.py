"""One row of a deviation table: 'D1 | what changes | migrated=TEST[,TEST]', naming the tests one change migrates."""

from __future__ import annotations

from dataclasses import dataclass


MIGRATED_PREFIX = "migrated="


@dataclass(frozen=True)
class DeviationRow:
    identifier: str
    change: str
    migrated: tuple[str, ...]

    @classmethod
    def parse(cls, text: str) -> DeviationRow:
        """The row the text states; ValueError when it is not three parts with at least one migrated test."""
        parts = [part.strip() for part in text.split("|")]
        if len(parts) != 3 or not parts[0] or not parts[1]:
            raise ValueError("a row is 'D1 | what changes | migrated=TEST'")
        if not parts[2].startswith(MIGRATED_PREFIX):
            raise ValueError("the third part of a row starts with 'migrated='")
        migrated = tuple(
            name.strip()
            for name in parts[2][len(MIGRATED_PREFIX) :].split(",")
            if name.strip()
        )
        if not migrated:
            raise ValueError("a row names at least one migrated test after 'migrated='")
        return cls(identifier=parts[0], change=parts[1], migrated=migrated)
