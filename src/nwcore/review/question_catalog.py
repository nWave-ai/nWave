"""The question lists as one value: every question row in file order, the closed defect kinds, the declared prose of the
producer templates, and the answer header of each list."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.defect_kind import DefectKind
    from nwcore.review.prose_entry import ProseEntry
    from nwcore.review.question_header import QuestionHeader
    from nwcore.review.question_list import QuestionList
    from nwcore.review.question_row import QuestionRow


@dataclass(frozen=True)
class QuestionCatalog:
    questions: tuple[QuestionRow, ...]
    defect_kinds: tuple[DefectKind, ...]
    prose: tuple[ProseEntry, ...]
    headers: tuple[QuestionHeader, ...]

    def rows_of(self, list_name: QuestionList) -> tuple[QuestionRow, ...]:
        """The rows of one list, in the order of the file."""
        return tuple(row for row in self.questions if row.list_name is list_name)

    def header_of(self, list_name: QuestionList) -> QuestionHeader:
        """The one header that answers for a list; the reader refuses a catalog where a list has none or two."""
        return next(header for header in self.headers if list_name in header.lists)
