"""Runs a precondition table over facts and returns every row that does not hold, in table order.

The runner decides; it never words a refusal. The caller names each failure's refusal and words it. An empty tuple admits.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.flow.precondition_failure import PreconditionFailure
from nwcore.domain.flow.predicates.vocabulary import PREDICATES


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.flow.precondition import Precondition
    from nwcore.domain.flow.precondition_table import PreconditionTable


def admit(
    table: PreconditionTable, facts: Mapping[str, object]
) -> tuple[PreconditionFailure, ...]:
    return tuple(
        PreconditionFailure(
            order=row.order, predicate=row.predicate, refusal=row.refusal
        )
        for row in table.ordered()
        if not _holds(row, facts)
    )


def _holds(row: Precondition, facts: Mapping[str, object]) -> bool:
    predicate = PREDICATES.get(row.predicate)
    if predicate is None:
        raise ValueError(
            f"WHAT: the precondition row at order {row.order} names the predicate '{row.predicate}', which the closed vocabulary does not hold. "
            "WHY: a row may check only a predicate the vocabulary decides. "
            "HOW: name a predicate of the vocabulary, or add the predicate with its second user."
        )
    return predicate(facts, row.args)
