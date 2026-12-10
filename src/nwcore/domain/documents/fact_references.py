"""Fact references of a handoff: typed TEXT slots become markers, and the markers expand to the fact text once."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, fields, is_dataclass, replace
from functools import reduce
from typing import TYPE_CHECKING, Any, TypeVar

from nwcore.record.record import Record
from nwcore.text.fence import fenced
from nwcore.text.fence_reference import FactReference


if TYPE_CHECKING:
    from nwcore.domain.documents.dataclass_instance import DataclassInstance

    HandoffT = TypeVar("HandoffT", bound=DataclassInstance)


def _literal_strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for key, child in value.items():
            yield key
            yield from _literal_strings(child)
    elif isinstance(value, (tuple, list)):
        for child in value:
            yield from _literal_strings(child)
    elif is_dataclass(value):
        for field in fields(value):
            yield from _literal_strings(getattr(value, field.name))


@dataclass(frozen=True)
class FactReferences:
    facts: Record
    marker: str

    def project(self, handoff: HandoffT) -> HandoffT:
        return replace(
            handoff,
            facts=Record(
                (identity, FactReference(identity, self.marker))
                for identity in self.facts
            ),
        )

    def expand(self, text: str) -> str:
        pattern = re.compile(
            re.escape(self.marker) + r"(F[1-9][0-9]*)" + re.escape(self.marker)
        )
        matches = tuple(pattern.finditer(text))
        repeated = frozenset(
            identity
            for identity, count in Counter(match[1] for match in matches).items()
            if count > 1
        )

        def append(
            state: tuple[tuple[str, ...], int, frozenset[str]],
            match: re.Match[str],
        ) -> tuple[tuple[str, ...], int, frozenset[str]]:
            parts, end, seen = state
            identity = match[1]
            printed = (
                f"[{identity}] (above)"
                if identity in seen
                else (f"[{identity}]\n" if identity in repeated else "")
                + fenced(self.facts[identity], language="").rstrip("\n")
            )
            return (
                (*parts, text[end : match.start()], printed),
                match.end(),
                seen | {identity},
            )

        initial: tuple[tuple[str, ...], int, frozenset[str]] = ((), 0, frozenset())
        parts, end, _ = reduce(append, matches, initial)
        return "".join((*parts, text[end:]))


def handoff_fact_references(
    handoff: Any, literals: tuple[object, ...] = ()
) -> FactReferences | None:
    """Mark only typed TEXT slots; keep literal fields and supplied evidence verbatim."""
    if any(isinstance(text, FactReference) for text in handoff.facts.values()):
        return None
    longest = max(
        (
            len(run[0])
            for text in _literal_strings((handoff, literals))
            for run in re.finditer(r"~+", text)
        ),
        default=0,
    )
    return FactReferences(handoff.facts, "~" * (longest + 2))
