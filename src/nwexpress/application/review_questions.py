"""The question lists the reviewer's packet prints for a delivery: the lists its schema names, and the rows the recorded size asks.

A delivery is judged by the subject its schema version names (a refactoring delivery on express-refactor by the refactor
subject of the catalog); every other schema is judged by the four packet lists. The subject follows the schema, not the
work size. Pure: the schema bytes, the size and the production fact are passed in, and the catalog is read once from nwcore's question document.
production_of is the one read of the change, from git, and it is passed on as a value.
The text is the output of nwcore's renderer, the one nwdes prints, so the same rows print the same bytes in both tools.
The examine list is not printed here: its wiring is a later slice.
"""

from __future__ import annotations

import tomllib
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.result.outcome import Refused
from nwcore.review.delta_paths import touches_production
from nwcore.review.question_answerer import QuestionAnswerer
from nwcore.review.question_catalog import QuestionCatalog
from nwcore.review.question_list import QuestionList
from nwcore.review.question_size import QuestionSize
from nwcore.review.questions_data import DOCUMENT
from nwcore.review.read_questions import read_question_rows, read_questions
from nwcore.review.render_questions import render_questions
from nwcore.review.review_subject_lists import SUBJECT_LISTS
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.plugin_check.plugin_files import is_rows_name
from nwexpress.domain.plugin_check.shown_name import shown_defect, shown_name
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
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


def names_of(workspace: Workspace) -> frozenset[str] | None:
    """The paths the change from the baseline to the working tree holds, uncommitted and untracked files included, as the
    candidate identity covers them. None when the change cannot be read. The packet reads it once and passes it on, so the
    production and changed questions share one git read (t-1142, round 5)."""
    baseline = BaselineStore(workspace).read()
    if not baseline.is_available:
        return None
    try:
        return change_of(baseline, working=True).names()
    except GitDiffError:
        return None


def production_from(names: frozenset[str] | None) -> bool | None:
    """Whether the change holds a production file, from names_of. None when the change cannot be read: then every row is asked."""
    return None if names is None else touches_production(names)


def changed_from(names: frozenset[str] | None) -> tuple[str, ...] | None:
    """The paths of the change, sorted, from names_of. None when the change cannot be read, so no test change is judged as none."""
    return None if names is None else tuple(sorted(names))


def production_of(workspace: Workspace) -> bool | None:
    """Whether the change from the baseline to the working tree holds a production file, uncommitted and untracked files
    included, as the candidate identity covers them. None when the change cannot be read: then every row is asked."""
    return production_from(names_of(workspace))


def changed_of(workspace: Workspace) -> tuple[str, ...] | None:
    """The paths the change from the baseline to the working tree holds, uncommitted and untracked files included, as
    the candidate identity covers them. None when the change cannot be read, so no test change is judged as none."""
    return changed_from(names_of(workspace))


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
    catalogue: QuestionCatalog | None = None,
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
        for row in (_CATALOG if catalogue is None else catalogue).rows_of(name)
        if chosen in row.sizes
        and row.answerer is answerer
        and row.applies_to(production)
    )


PROMPT_HEADING = "## The rows the independent reviewer will answer about this delivery"
PROMPT_CAVEAT = (
    "A row about production code is asked only for a change that holds a production file; "
    "the review packet states which rows apply to the change."
)


def copy_catalogue(files: dict[str, bytes]) -> QuestionCatalog | None:
    """The question catalogue of a plugin run's pack copy: every rows file of the copy (a name ending in -rows.toml), read by the
    rows reader in name order. None for a copy with no rows file, so the built-in catalogue is used. A rows file that does not
    decode or does not read is refused with the reader's defects."""
    names = sorted(name for name in files if is_rows_name(name))
    if not names:
        return None
    rows: list = []
    for name in names:
        try:
            document = tomllib.loads(files[name].decode("utf-8"))
        except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
            raise Refusal(
                refusal_id=RefusalId.CONFIGURATION_MALFORMED,
                what=f"the rows file {shown_name(name)} of the run's pack copy does not decode: {shown_name(str(error))}",
                why="the review rows a run prints come from that copy",
                how="restore the copy's bytes so that the rows file is valid TOML",
            ) from None
        read = read_question_rows(document)
        if isinstance(read, Refused):
            shown = [shown_defect(defect) for defect in read.defects]
            raise Refusal(
                refusal_id=RefusalId.CONFIGURATION_MALFORMED,
                what=f"the rows file {shown_name(name)} of the run's pack copy is refused: "
                + "; ".join(defect.what for defect in shown),
                why="the review rows a run prints come from that copy",
                how="restore the copy's bytes so that every row of the rows file reads",
            )
        rows.extend(read.value)
    return QuestionCatalog(tuple(rows), (), (), ())


def _shown_row(row, catalogue: QuestionCatalog | None) -> str:
    """The id of a prompt row: a plugin run's row id is text read from a plugin file, so it goes through shown_name; a base row
    is the built-in catalogue's, printed as it is."""
    return row.id if catalogue is None else shown_name(row.id)


def _shown_text(row, catalogue: QuestionCatalog | None) -> str:
    """The question text of a prompt row, shown as _shown_row shows the id."""
    return row.text if catalogue is None else shown_name(row.text)


def prompt_rows(
    size: str | None,
    content: bytes,
    catalogue: QuestionCatalog | None = None,
) -> str | None:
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
    rows = asked_rows(
        size, SUBJECT_LISTS[subject], production=None, catalogue=catalogue
    )
    caveat = (
        f"{PROMPT_CAVEAT}\n" if any(row.applies is not None for row in rows) else ""
    )
    return "".join(
        [
            "\n",
            PROMPT_HEADING,
            "\n",
            caveat,
            *(
                f"{_shown_row(row, catalogue)} {_shown_text(row, catalogue)}\n"
                for row in rows
            ),
        ]
    )
