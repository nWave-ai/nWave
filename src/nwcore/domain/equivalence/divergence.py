"""A differential failure: the seed and index that produced the case, and the first difference the case showed."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.equivalence.finding import Finding


if TYPE_CHECKING:
    from nwcore.domain.equivalence.difference import Difference


@dataclass(frozen=True)
class Divergence:
    seed: int
    index: int
    difference: Difference

    def finding(self) -> Finding:
        inner = self.difference.finding
        return Finding(
            what=f"the old and new sides diverge on case {self.index} of seed {self.seed}: {inner.what}",
            why=inner.why,
            how=(
                f"{inner.how}; replay this case alone with "
                f"random.Random({f'{self.seed}:{self.index}'!r})"
            ),
        )
