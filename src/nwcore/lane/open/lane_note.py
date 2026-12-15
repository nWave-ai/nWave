"""A note of a successful open: a condition the flavour reports on its own channel, never a refusal. The kind and the fact
names are checked when the note is made, so a lookup compares exact texts only."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.lane.open.note_kind import NoteKind
from nwcore.lane.open.records import (
    check_facts,
    require_fact_name,
    require_kind,
    safe_text,
    text_or_none,
)


@dataclass(frozen=True)
class LaneNote:
    kind: NoteKind
    facts: tuple[tuple[str, object], ...] = ()

    def __post_init__(self) -> None:
        require_kind(self.kind, NoteKind, "note kind")
        check_facts(self.facts, "note")

    def fact(self, name: str) -> object:
        """The value of one fact the note carries; a name the note does not carry is a programming error."""
        require_fact_name(name)
        for key, value in self.facts:
            if text_or_none(key) == name:
                return value
        raise KeyError(
            "the note " + self.kind.value + " carries no fact " + safe_text(name)
        )
