"""The branch that reclaim may delete. Only admission produces one, and admission refuses a protected trunk name."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.arguments.checks import exact_text, exact_texts, refused_by_value
from nwcore.domain.lane.blocker import Blocker
from nwcore.domain.lane.blocker_kind import BlockerKind


@dataclass(frozen=True)
class DeliveryBranch:
    """A branch that reclaim may delete. The only way to hold one is admit, which refuses a protected trunk name."""

    name: str

    @classmethod
    @refused_by_value
    def admit(cls, name: str, protected: frozenset[str]) -> DeliveryBranch | Blocker:
        admitted = exact_text(name, "DeliveryBranch.admit", "name")
        protected_names = exact_texts(
            protected, frozenset, "DeliveryBranch.admit", "protected"
        )
        if admitted in protected_names:
            return Blocker(BlockerKind.PROTECTED, admitted)
        return cls(admitted)
