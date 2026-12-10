"""An ordered precondition table: its rows, read in the order of their place, each place held by one row only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.flow.precondition import Precondition


@dataclass(frozen=True)
class PreconditionTable:
    rows: tuple[Precondition, ...]

    def __post_init__(self) -> None:
        orders = [row.order for row in self.rows]
        if len(set(orders)) != len(orders):
            raise ValueError(
                "WHAT: a precondition table places two rows at one order. "
                "WHY: the rows of a table are read in the order of their place, and two rows at one place have no order between them. "
                "HOW: give each row its own order."
            )

    def ordered(self) -> tuple[Precondition, ...]:
        return tuple(sorted(self.rows, key=lambda row: row.order))
