"""Checks the wording of each [[refusal]] row with the template binder, so its holes are the holes it declares.

The WHAT, WHY and HOW of a row are one template with the DOUBLE_BRACE syntax. Bound with every declared hole given a value, the
binder refuses each undeclared placeholder, each declared hole the three texts never use, and each malformed delimiter, once
each, in one pass. The binder's defects are kept; their origin is prefixed by the row, so two rows never share one.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from nwcore.binding.bind import Dual, bind
from nwcore.binding.syntax import Syntax
from nwcore.binding.template import Template
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.domain.flow.table_row import TableRow
    from nwcore.result.defect import Defect


def check_refusal_wording(rows: Sequence[TableRow], defects: list[Defect]) -> None:
    for row in rows:
        texts = [row.values.get(key) for key in ("what", "why", "how")]
        if not all(isinstance(text, str) for text in texts):
            continue
        holes = tuple(row.values.get("holes", ()))
        template = Template(
            name=row.origin, text="\n".join(texts), syntax=Syntax.DOUBLE_BRACE
        )
        values = {hole: Dual(text="x", items=("x",)) for hole in holes}
        outcome = bind(template, holes, values)
        if isinstance(outcome, Refused):
            defects.extend(
                replace(defect, origin=f"{row.origin} {defect.origin}")
                for defect in outcome.defects
            )
