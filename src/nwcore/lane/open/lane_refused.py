"""A refusal of a lane open as data: its kind and the facts its flavour words it with. Nothing is written when it is returned,
or everything the open wrote is removed first. The kind and the fact names are checked when the record is made, so a
lookup compares exact texts only."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.lane.open.records import (
    check_facts,
    require_fact_name,
    require_kind,
    safe_text,
    text_or_none,
)
from nwcore.lane.open.refusal_kind import RefusalKind


@dataclass(frozen=True)
class LaneRefused:
    kind: RefusalKind
    facts: tuple[tuple[str, object], ...] = ()

    def __post_init__(self) -> None:
        require_kind(self.kind, RefusalKind, "refusal kind")
        check_facts(self.facts, "refusal")

    def fact(self, name: str) -> object:
        """The value of one fact the kind carries; a name the kind does not carry is a programming error."""
        require_fact_name(name)
        for key, value in self.facts:
            if text_or_none(key) == name:
                return value
        raise KeyError(
            "the refusal " + self.kind.value + " carries no fact " + safe_text(name)
        )
