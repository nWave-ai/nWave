"""The deviation table of an equivalence step: the statement none, or one row per change of a public interface or port.

A row is 'D1 | what changes | migrated=TEST[,TEST]' (DeviationRow, in its own module). Its migrated tests are the JUnit
names of the tests the change moves to the new interface. The table is the one record of those tests: craft does not
repeat them in a second list.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.domain.deviation_row import DeviationRow


if TYPE_CHECKING:
    from collections.abc import Sequence


NONE_STATEMENT = "none"


@dataclass(frozen=True)
class DeviationTable:
    rows: tuple[DeviationRow, ...]

    @classmethod
    def of(cls, items: Sequence[str]) -> DeviationTable:
        """The table the items state: exactly the statement none, or one or more rows; ValueError names each other item."""
        texts = [str(item).strip() for item in items]
        if texts == [NONE_STATEMENT]:
            return cls(rows=())
        if not texts:
            raise ValueError("the table holds no item")
        rows: list[DeviationRow] = []
        problems: list[str] = []
        for text in texts:
            if text == NONE_STATEMENT:
                problems.append("'none' stands alone, it is not one of several items")
                continue
            try:
                rows.append(DeviationRow.parse(text))
            except ValueError as error:
                problems.append(f"'{text}' is not a row: {error}")
        if problems:
            raise ValueError("; ".join(problems))
        return cls(rows=tuple(rows))
