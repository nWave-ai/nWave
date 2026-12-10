"""The question lists the reviewer's packet prints for a delivery: the lists its schema names, and the rows the recorded size asks.

A delivery is judged by the subject its schema version names (a refactoring delivery on express-refactor by the refactor
subject of the catalog); every other schema is judged by the four packet lists. The subject follows the schema, not the
work size. Pure: the schema bytes, the size and the production fact are passed in, and the catalog is read once from nwcore's question document.
production_of is the one read of the change, from git, and it is passed on as a value.
The text is the output of nwcore's renderer, the one nwdes prints, so the same rows print the same bytes in both tools.
The examine list is not printed here: its wiring is a later slice.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.result.outcome import Refused
from nwcore.review.delta_paths import touches_production
from nwcore.review.question_answerer import QuestionAnswerer
from nwcore.review.question_list import QuestionList
from nwcore.review.question_size import QuestionSize
from nwcore.review.questions_data import DOCUMENT
from nwcore.review.read_questions import read_questions
from nwcore.review.render_questions import render_questions
from nwcore.review.review_subject_lists import SUBJECT_LISTS
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.infrastructure.baseline_store import BaselineStore, change_of


if TYPE_CHECKING:
    from nwexpress.infrastructure.workspace import Workspace


PACKET_LISTS = (
    QuestionList.REQUIREMENTS,
    QuestionList.ARCHITECTURE,
    QuestionList.TESTS,
    QuestionList.CODE,
)
SUBJECT_BY_VERSION = MappingProxyType({"refactor-v1": "refactor", "fix-v1": "fix"})
NOT_RECORDED = (
    "work size is not recorded: the packet prints no question rows; "
    "record the size with work set --size S, M or L"
)


def _catalog():
    read = read_questions(DOCUMENT)
    if isinstance(read, Refused):
        raise RuntimeError(read.defects[0].what)
    return read.value


_CATALOG = _catalog()


def lists_for_schema(content: bytes) -> tuple[QuestionList, ...]:
    """The lists a delivery on the schema bytes is reviewed by: its subject's list, else the packet lists."""
    subject = SUBJECT_BY_VERSION.get(LengthFloors.declared_version(content))
    if subject is None:
        return PACKET_LISTS
    return SUBJECT_LISTS[subject]


def lists_of_workspace(workspace: Workspace) -> tuple[QuestionList, ...]:
    """The lists of the delivery in this workspace, read from the schema copy it holds."""
    return lists_for_schema(workspace.schema_path.read_bytes())


def production_of(workspace: Workspace) -> bool | None:
    """Whether the change from the baseline to the working tree holds a production file, uncommitted and untracked files
    included, as the candidate identity covers them. None when the change cannot be read: then every row is asked."""
    baseline = BaselineStore(workspace).read()
    if not baseline.is_available:
        return None
    try:
        names = change_of(baseline, working=True).names()
    except GitDiffError:
        return None
    return touches_production(names)


def question_block(
    size: str | None,
    lists: tuple[QuestionList, ...],
    production: bool | None,
) -> tuple[str, ...]:
    """The lines of the question lists for the size, or the one loud line when no size is recorded. A row that does not apply
    to the change prints with its status and is not asked."""
    if size is None:
        return (NOT_RECORDED,)
    rendered = render_questions(
        _CATALOG, lists, QuestionSize(size), production=production
    )
    if isinstance(rendered, Refused):
        raise RuntimeError(rendered.defects[0].what)
    return tuple(rendered.value.splitlines())


def asked_rows(
    size: str | None,
    lists: tuple[QuestionList, ...],
    answerer: QuestionAnswerer = QuestionAnswerer.REVIEWER,
    *,
    production: bool | None,
) -> tuple:
    """The rows of the answerer that the packet prints for the size, the lists and the change, in print order: the ones a
    verdict needs answered. The reviewer's rows by default; the self-review asks the author's rows (ADR-CORE-004 A5). A row
    that applies to production code is not asked for a change that holds none. With no recorded size (None) no row is asked:
    the callers refuse with the size, and nothing is derived from an empty list."""
    if size is None:
        return ()
    chosen = QuestionSize(size)
    return tuple(
        row
        for name in lists
        for row in _CATALOG.rows_of(name)
        if chosen in row.sizes
        and row.answerer is answerer
        and row.applies_to(production)
    )


PROMPT_HEADING = "## The rows the independent reviewer will answer about this delivery"
PROMPT_CAVEAT = (
    "A row about production code is asked only for a change that holds a production file; "
    "the review packet states which rows apply to the change."
)


def prompt_rows(size: str | None, content: bytes) -> str | None:
    """The review rows the executor prompt prints for a delivery whose schema has a short review list (fix or refactor): a
    heading, then one line per row with its id and question text, the rows asked for the size by the same selection the
    packet uses. None for a schema with the long packet list, which prints no rows. The prompt is written before any change
    exists and may not read one, so every row is listed as asked for a change of unknown content; the caveat tells that a row
    about production code applies only to a change that holds a production file."""
    subject = SUBJECT_BY_VERSION.get(LengthFloors.declared_version(content))
    if subject is None:
        return None
    if size is None:
        return f"\n{PROMPT_HEADING}\n{NOT_RECORDED}\n"
    rows = asked_rows(size, SUBJECT_LISTS[subject], production=None)
    caveat = (
        f"{PROMPT_CAVEAT}\n" if any(row.applies is not None for row in rows) else ""
    )
    return "".join(
        [
            "\n",
            PROMPT_HEADING,
            "\n",
            caveat,
            *(f"{row.id} {row.text}\n" for row in rows),
        ]
    )
