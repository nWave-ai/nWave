"""The question rows a review prompt prints for some lists and a Request size, in the order the renderer prints them.

This is the one rule of which rows are asked: the renderer prints these rows, and the answer check and the verdict take the
same rows, so a row a reviewer may answer is exactly a row the prompt printed. Only the rows the reviewer answers are asked; the
author's self-review rows are asked by the self-review (ADR-CORE-004 A5). A size of None prints every reviewer row (the Request
size is not recorded yet), matching the renderer.

The same module selects the rows of one answerer for a schema field that names it (rows = "author"): the ids of those rows, and
the ids of those whose proof is reading (the locator rows). The schema names no id by literal (ADR-CORE-004 L-Q7).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwcore.review.question_answerer import QuestionAnswerer
from nwcore.review.question_proof import QuestionProof
from nwcore.review.questions_data import DOCUMENT
from nwcore.review.read_questions import read_questions


if TYPE_CHECKING:
    from nwcore.review.question_catalog import QuestionCatalog
    from nwcore.review.question_list import QuestionList
    from nwcore.review.question_row import QuestionRow
    from nwcore.review.question_size import QuestionSize


def printed_question_rows(
    catalog: QuestionCatalog,
    lists: tuple[QuestionList, ...],
    size: QuestionSize | None = None,
) -> tuple[QuestionRow, ...]:
    return tuple(
        row
        for name in lists
        for row in catalog.rows_of(name)
        if row.answerer is QuestionAnswerer.REVIEWER
        and (size is None or size in row.sizes)
    )


def rows_of_answerer(
    catalog: QuestionCatalog, answerer: QuestionAnswerer
) -> tuple[QuestionRow, ...]:
    """The rows the answerer answers, in the order of the catalog file."""
    return tuple(row for row in catalog.questions if row.answerer is answerer)


def ids_of_answerer(
    catalog: QuestionCatalog, word: str
) -> Built[tuple[tuple[str, ...], tuple[str, ...]]] | Refused:
    """The ids of the rows of the answerer named by word, and the ids of those whose proof is reading (the locator rows)."""
    answerers = {answerer.value: answerer for answerer in QuestionAnswerer}
    if word not in answerers:
        return refuse(
            f"the answerer '{word}' is unknown",
            f"a schema field names the answerer whose rows it takes, and the answerers are {', '.join(answerers)}",
            f"name one of {', '.join(answerers)} in the rows key of the field",
        )
    rows = rows_of_answerer(catalog, answerers[word])
    return Built(
        (
            tuple(row.id for row in rows),
            tuple(row.id for row in rows if row.proof is QuestionProof.READING),
        )
    )


def shipped_ids_of_answerer(
    word: str,
) -> Built[tuple[tuple[str, ...], tuple[str, ...]]] | Refused:
    """ids_of_answerer over the shipped catalog, read from its generated module."""
    read = read_questions(DOCUMENT)
    if isinstance(read, Refused):
        return read
    return ids_of_answerer(read.value, word)
