"""One answer header of the question lists: the lists it answers for, and the text that tells the answerer what each answer means.

Every list has exactly one header in the data (the reader checks it). The renderer prints the header once above the rows of
its lists, so the answer vocabulary of a list is its own data and never a second copy in a template or in the renderer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from nwcore.review.parse_header_lists import parse_header_lists


if TYPE_CHECKING:
    from nwcore.review.question_list import QuestionList


@dataclass(frozen=True)
class QuestionHeader:
    lists: tuple[QuestionList, ...] = field(metadata={"parse": parse_header_lists})
    text: str
