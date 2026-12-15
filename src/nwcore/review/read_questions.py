"""Reads the decoded question data into a QuestionCatalog, or every defect of it in one refusal.

The document holds four arrays of tables, questions, defect_kinds, prose and headers, each required (an empty array when there
are none). Each table is read by read_question_record. Across them the reader checks that every row id is held by one row,
that every gate names an existing row, that a voice both row has its do and a voice review row has none, that a locator is
path:line, and that a prose lead is declared once per recipe. Pure: the decoded document goes in, the catalog or the
refusal comes out.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import TYPE_CHECKING, Any

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal
from nwcore.review.defect_kind import DefectKind
from nwcore.review.prose_entry import ProseEntry
from nwcore.review.question_catalog import QuestionCatalog
from nwcore.review.question_header import QuestionHeader
from nwcore.review.question_list import QuestionList
from nwcore.review.question_row import QuestionRow
from nwcore.review.question_voice import QuestionVoice
from nwcore.review.read_question_record import read_question_record


if TYPE_CHECKING:
    from collections.abc import Mapping


_SOURCE = "src/nwcore/review/questions.toml"
_LOCATOR = re.compile(r".+:[0-9]+")


def read_questions(document: Mapping[str, Any]) -> Built[QuestionCatalog] | Refused:
    defects: list[Defect] = []
    rows = _read_table(document, "questions", QuestionRow, defects)
    kinds = _read_table(document, "defect_kinds", DefectKind, defects)
    prose = _read_table(document, "prose", ProseEntry, defects)
    headers = _read_table(document, "headers", QuestionHeader, defects)
    defects.extend(_repeated(tuple(row.id for row in rows), "questions", "id"))
    defects.extend(_repeated(tuple(kind.id for kind in kinds), "defect_kinds", "id"))
    defects.extend(
        _repeated(
            tuple((entry.recipe, entry.lead) for entry in prose),
            "prose",
            "recipe and lead",
        )
    )
    defects.extend(_unknown_gates(rows))
    defects.extend(_voice_defects(rows))
    defects.extend(_locator_defects(rows))
    defects.extend(_header_coverage_defects(headers))
    if defects:
        return Refused(Refusal(defects[0], tuple(defects[1:])))
    return Built(
        QuestionCatalog(tuple(rows), tuple(kinds), tuple(prose), tuple(headers))
    )


def read_question_rows(
    document: Mapping[str, Any],
) -> Built[tuple[QuestionRow, ...]] | Refused:
    """The rows of one decoded rows document that holds a questions table only: the row reads and the cross-checks of read_questions
    that concern rows (unique ids, gates that name a row, voice, locator form). Pure: the decoded document goes in, the rows or the
    refusal comes out. A document of another shape is refused with the same defects read_questions would give for its questions."""
    defects: list[Defect] = []
    rows = _read_table(document, "questions", QuestionRow, defects)
    defects.extend(_repeated(tuple(row.id for row in rows), "questions", "id"))
    defects.extend(_unknown_gates(rows))
    defects.extend(_voice_defects(rows))
    defects.extend(_locator_defects(rows))
    if defects:
        return Refused(Refusal(defects[0], tuple(defects[1:])))
    return Built(tuple(rows))


def _header_coverage_defects(headers: list) -> list[Defect]:
    """Every list has exactly one header: a list with none is unexplained, a list with two leaves the choice to the renderer."""
    defects: list[Defect] = []
    for name in QuestionList:
        owners = sum(1 for header in headers if name in header.lists)
        if owners != 1:
            defects.append(
                _defect(
                    what=f"the list {name.value} is answered by {owners} headers, not one",
                    why="a list prints exactly one answer header, which says what its answers mean; with none the answers are unexplained, with two the renderer would choose",
                    how=f"give {name.value} exactly one header: name it in the lists of one [[headers]] table in {_SOURCE}, and remove it from any other",
                    origin=f"header-coverage:{name.value}",
                )
            )
    return defects


def _read_table(
    document: Mapping[str, Any], section: str, record_type: type, defects: list[Defect]
) -> list:
    if section not in document:
        defects.append(_missing_section(section))
        return []
    tables = document[section]
    if not isinstance(tables, (list, tuple)):
        defects.append(_not_an_array(section))
        return []
    records = []
    for index, table in enumerate(tables):
        read = read_question_record(record_type, table, f"{section}[{index}]")
        if isinstance(read, Refused):
            defects.extend(read.defects)
        else:
            records.append(read.value)
    return records


def _repeated(keys: tuple, section: str, name: str) -> list[Defect]:
    counts = Counter(keys)
    return [
        _defect(
            what=f"{section} holds the {name} {key!r} {count} times",
            why="a key names one entry for the whole life of the list: answers, gates and history refer to it by that key alone",
            how=f"give each entry of {section} its own {name} in {_SOURCE}, and retire the copy by deleting its entry",
            origin=f"repeated:{section}:{key!r}",
        )
        for key, count in counts.items()
        if count > 1
    ]


def _unknown_gates(rows: list[QuestionRow]) -> list[Defect]:
    known = {row.id for row in rows}
    return [
        _defect(
            what=f"the row {row.id} is gated by '{row.gate}', which no row of questions names",
            why="a gated row is asked only when its gate row is answered yes; a gate with no row can never be answered, so the row is never asked",
            how=f"name an existing row id in the after column of {row.id} in {_SOURCE}, or add the gate row",
            origin=f"gate-missing:{row.id}",
        )
        for row in rows
        if row.gate is not None and row.gate not in known
    ]


def _voice_defects(rows: list[QuestionRow]) -> list[Defect]:
    defects = []
    for row in rows:
        if row.voice is QuestionVoice.BOTH and not row.do:
            defects.append(
                _defect(
                    what=f"the row {row.id} has voice both but no do",
                    why="a row with both voices states the producer's imperative of the same fact in do, and without it the producer's voice is missing",
                    how=f"add the producer's imperative as do to {row.id} in {_SOURCE}, or set voice to review",
                    origin=f"voice-without-do:{row.id}",
                )
            )
        if row.voice is QuestionVoice.REVIEW and row.do is not None:
            defects.append(
                _defect(
                    what=f"the row {row.id} has a do but voice review",
                    why="a do is the producer's voice; a review-only row carries none, so a reader cannot take it for an obligation",
                    how=f"set voice of {row.id} to both in {_SOURCE}, or remove its do",
                    origin=f"do-without-voice:{row.id}",
                )
            )
    return defects


def _locator_defects(rows: list[QuestionRow]) -> list[Defect]:
    return [
        _defect(
            what=f"the row {row.id} has the locator '{row.locator}' that is not path:line",
            why="a locator names the cited line of its source so the law can open it",
            how=f"write the locator of {row.id} as the repository path of the cited file, a colon and the line number",
            origin=f"locator:{row.id}",
        )
        for row in rows
        if row.locator is not None and not _LOCATOR.fullmatch(row.locator)
    ]


def _missing_section(section: str) -> Defect:
    return _defect(
        what=f"the question data has no '{section}' array",
        why="every array is read on every run, and an absent array would read as an empty list silently",
        how=f"add '{section} = []' or its tables to {_SOURCE}",
        origin=f"missing-section:{section}",
    )


def _not_an_array(section: str) -> Defect:
    return _defect(
        what=f"'{section}' in the question data is not an array of tables",
        why="the reader takes each table of the array in file order",
        how=f"write '{section}' in {_SOURCE} as [[{section}]] tables, or as an empty array",
        origin=f"not-array:{section}",
    )


def _defect(what: str, why: str, how: str, origin: str) -> Defect:
    return Defect(what=what, why=why, how=how, origin=origin)
