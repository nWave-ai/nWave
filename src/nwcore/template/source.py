"""A source of a template field: the placeholder it fills, the kind of fact it reads and the name of that fact."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class Source:
    placeholder: str
    kind: str
    name: str

    @classmethod
    def path(cls, placeholder: str, name: str | None = None) -> Self:
        return cls(placeholder, "path", name or placeholder)

    @classmethod
    def input(cls, placeholder: str, name: str | None = None) -> Self:
        return cls(placeholder, "input", name or placeholder)

    @classmethod
    def derivation(cls, placeholder: str, name: str | None = None) -> Self:
        return cls(placeholder, "derivation", name or placeholder)

    @classmethod
    def questions(cls, placeholder: str, name: str) -> Self:
        """The question lines of one review list, printed by the question renderer; the name is the list name."""
        return cls(placeholder, "questions", name)
