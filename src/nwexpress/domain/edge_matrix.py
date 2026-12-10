"""Every interface crossed with every category needs one cell: a case with its expected result, or a reasoned n/a.

The matrix cell grammar stays here (MatrixCell); the nwcore edge-matrix kind decides the pairs; the words of each refusal are
read from the generated module configuration/wording_edge_matrix.py, whose source is wording/edge_matrix.toml.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.checks.kinds.edge_matrix import EdgeMatrixSpec, decide_edge_matrix
from nwcore.kinds.prefixed_item import PrefixedItem
from nwexpress.configuration import wording_edge_matrix as words
from nwexpress.domain.fault import Fault
from nwexpress.domain.matrix_cell import MatrixCell
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwexpress.domain.field import Field


class EdgeMatrix:
    def __init__(
        self,
        field: Field,
        interfaces_field: Field,
        categories: tuple[str, ...],
        not_applicable_minimum: int,
    ) -> None:
        self._field = field
        self._interfaces_field = interfaces_field
        self._categories = categories
        self._not_applicable_minimum = not_applicable_minimum

    def check(self, items: list[str], interfaces: list[str]) -> None:
        cells = [self._cell(item, self._not_applicable_minimum) for item in items]
        code, subject, missing = decide_edge_matrix(
            EdgeMatrixSpec(tuple(self._categories)),
            tuple(interfaces),
            tuple((identifier, error is None) for identifier, error in cells),
        ).value
        refusal = words.DOCUMENT["refusal"]
        if code == "no_id":
            raise self._interfaces_field.refuse(
                RefusalId.PART_INVALID,
                refusal["no_id"].format(subject=subject),
                rejected=(subject,),
                fault=Fault.SYNTAX,
            )
        if code == "malformed":
            item = items[int(subject)]
            raise self._field.refuse(
                RefusalId.PART_INVALID,
                refusal["malformed"].format(item=item, detail=cells[int(subject)][1]),
                rejected=(item,),
                missing=missing,
                fault=Fault.SYNTAX,
            )
        if code == "unknown_pair":
            item = items[int(subject)]
            raise self._field.refuse(
                RefusalId.PART_INVALID,
                refusal["unknown_pair"].format(
                    item=item, identifier=cells[int(subject)][0]
                ),
                rejected=(item,),
                fault=Fault.UNKNOWN_NAME,
            )
        if code == "missing_pairs":
            raise self._field.refuse(
                RefusalId.CHECK_FAILED,
                refusal["missing_pairs"].format(missing=", ".join(missing)),
                missing=missing,
                fault=Fault.COVERAGE,
            )

    @staticmethod
    def _cell(item: str, minimum: int) -> tuple[str | None, str | None]:
        try:
            return MatrixCell.parse(item, minimum).identifier, None
        except ValueError as error:
            return PrefixedItem(item).identifier, str(error)
