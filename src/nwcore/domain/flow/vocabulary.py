"""The closed vocabulary of a flow pack: the names a table cell may use, as the composition root registers them.

A record is registered by its name and its member names, so a projection can name a record the pack does not declare, and
its picks are checked against the members the composition root registered for it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class Vocabulary:
    """One set of registered names per cell kind. A cell of a kind may name only a name of that kind's set."""

    predicates: frozenset[str] = frozenset()
    cores: frozenset[str] = frozenset()
    judges: frozenset[str] = frozenset()
    derivations: frozenset[str] = frozenset()
    roles: frozenset[str] = frozenset()
    # The admission scopes and refusal names the composition root freezes at build time (ADR-CORE-002 OP1 = B, C1 = a):
    # an admit row names one scope and one refusal from these sets, not from a row of the pack.
    scopes: frozenset[str] = frozenset()
    refusals: frozenset[str] = frozenset()
    record_members: Mapping[str, frozenset[str]] = field(
        default_factory=lambda: MappingProxyType({})
    )
    # Per registered record, the members that have no field schema. The field printer cannot print them, so a section that
    # picks one must name the core that prints it.
    unschemed_members: Mapping[str, frozenset[str]] = field(
        default_factory=lambda: MappingProxyType({})
    )

    def names_of(self, kind: str) -> frozenset[str]:
        return {
            "predicate": self.predicates,
            "core": self.cores,
            "judge": self.judges,
            "derivation": self.derivations,
            "role": self.roles,
            "scope": self.scopes,
            "refusal": self.refusals,
            "record": frozenset(self.record_members),
        }[kind]

    def members_of(self, record: str) -> frozenset[str]:
        return self.record_members.get(record, frozenset())
