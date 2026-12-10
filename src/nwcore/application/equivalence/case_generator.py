"""A case generator: from a seeded random source it builds one case. Two runs with the same seed build the same case."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    import random

    from nwcore.domain.equivalence.case import Case
    from nwcore.domain.equivalence.finding import Finding


class CaseGenerator(Protocol):
    def __call__(self, rng: random.Random) -> Case | Finding: ...
