"""The one renderer of question text: the lines a template prints for the lists it names, and the producer obligations it
names. Pure and byte-stable.

A template fills a hole with the text this module returns; the shared binder (nwcore.binding) inserts it, so the hole
mechanism is the existing one. The hole names are derived here and nowhere else:

    list requirements      -> hole questions_requirements
    list architecture      -> hole questions_architecture
    list tests             -> hole questions_tests
    list code              -> hole questions_code
    list examine           -> hole questions_examine
    recipe craft.impl-v4   -> hole obligations_craft_impl_v4   (dots and dashes become underscores)
    recipe oracle.atd-v4   -> hole obligations_oracle_atd_v4

A question list prints the answer header its data gives it (one header per list, the reader checks it), once per distinct
header in the order the lists are requested, then one line per question: `ID [B] (S M L) text A no <expectation>. When:
<condition>.`. The header says what the answers of its lists mean; the expectation names what a no carries, by the row's
proof, and never repeats the locator. The lists print in the order requested, each list in the file order of its rows. The
row's why is documentary and never printed.
An obligation line is `- do`, one per row of voice both that names the recipe, in file order. Every such line is written
here and nowhere else (law LAW-one-resolver). An empty list, a repeated list, an empty request and a recipe with no
obligation row are refused, never printed as nothing.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from nwcore.result.checks import refuse
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal
from nwcore.review.question_answerer import QuestionAnswerer
from nwcore.review.question_proof import QuestionProof
from nwcore.review.question_voice import QuestionVoice


if TYPE_CHECKING:
    from nwcore.review.question_catalog import QuestionCatalog
    from nwcore.review.question_list import QuestionList
    from nwcore.review.question_row import QuestionRow
    from nwcore.review.question_size import QuestionSize


_SOURCE = "src/nwcore/review/questions.toml"
_EXPECTATION = {
    QuestionProof.CASE: "A no gives a reproduction",
    QuestionProof.ABSENCE: "A no names the missing item",
    QuestionProof.READING: "A no gives expected and observed",
}


def questions_hole(list_name: QuestionList) -> str:
    return f"questions_{list_name.value}"


def obligations_hole(recipe: str) -> str:
    return "obligations_" + re.sub(r"[.\-]", "_", recipe)


NOT_APPLICABLE = "not applicable: no production file in the change"


def question_line(row: QuestionRow, production: bool | None = None) -> str:
    sizes = " ".join(size.value for size in row.sizes)
    when = f" When: {row.condition}." if row.condition else ""
    status = "" if row.applies_to(production) else f" Status: {NOT_APPLICABLE}."
    return f"{row.id} [{row.binding.value}] ({sizes}) {row.text} {_EXPECTATION[row.proof]}.{when}{status}\n"


def render_questions(
    catalog: QuestionCatalog,
    lists: tuple[QuestionList, ...],
    size: QuestionSize | None = None,
    only: frozenset[str] | None = None,
    production: bool | None = None,
) -> Built[str] | Refused:
    """The headers and the rows of the lists, in the order requested. Each distinct header prints once, above the rows of the
    first list it answers for. A row prints at a size its sizes name; with no size recorded (None) every row prints, so the
    reviewer is never asked less than the catalog holds. With only, a row prints only when its id is in it: a reopened review
    prints the rows its round asks, and nothing else. With production False (the change holds no production file) a row that
    applies to production prints with the status that it does not apply; None (the change is unknown) prints every row as asked."""
    defects = _request_defects(catalog, lists)
    if defects:
        return Refused(Refusal(defects[0], tuple(defects[1:])))
    headers = tuple(dict.fromkeys(catalog.header_of(name) for name in lists))
    head = "".join(header.text + "\n" for header in headers)
    text = "".join(
        question_line(row, production)
        for name in lists
        for row in catalog.rows_of(name)
        if row.answerer is QuestionAnswerer.REVIEWER
        and (size is None or size in row.sizes)
        and (only is None or row.id in only)
    )
    return Built(head + text)


def render_obligations(catalog: QuestionCatalog, recipe: str) -> Built[str] | Refused:
    rows = tuple(
        row
        for row in catalog.questions
        if row.source == f"producer:{recipe}" and row.voice is QuestionVoice.BOTH
    )
    if not rows:
        return refuse(
            f"no obligation row names the producer {recipe}",
            "a producer hole prints the obligations of its recipe, and a recipe with none would print nothing silently",
            f'add a row with from = "producer:{recipe}" and voice = "both" to {_SOURCE}, or remove the hole',
        )
    return Built("".join(f"- {row.do}\n" for row in rows))


def _request_defects(
    catalog: QuestionCatalog, lists: tuple[QuestionList, ...]
) -> list[Defect]:
    if not lists:
        return [
            Defect(
                what="no question list is named",
                why="a placeholder names at least one list, and an empty request would print nothing silently",
                how="name one of the lists requirements, architecture, tests, code or examine in the placeholder",
                origin="no-list",
            )
        ]
    defects = [
        Defect(
            what=f"the list {name.value} is named twice in one request",
            why="a repeated list prints its questions twice, and the reviewer answers each id once",
            how=f"name {name.value} once in the placeholder",
            origin=f"repeated-list:{name.value}",
        )
        for name in dict.fromkeys(lists)
        if lists.count(name) > 1
    ]
    defects += [
        Defect(
            what=f"the list {name.value} holds no question",
            why="a list with no rows prints nothing, so the reviewer is asked nothing and the gap is silent",
            how=f'add a row with list = "{name.value}" to {_SOURCE}, or remove the placeholder that names it',
            origin=f"empty-list:{name.value}",
        )
        for name in dict.fromkeys(lists)
        if not catalog.rows_of(name)
    ]
    return defects
