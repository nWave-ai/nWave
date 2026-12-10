"""The rows a reopened review asks again: the rows of its round, derived from the earlier answers, the delta and the floor (ADR-CORE-004 A7).

Pure. The printed rows of the subject and size, the answers of the earlier rounds by question id, the paths the delta changed,
and whether an earlier rejection held a danger-floor finding are passed in; the asked rows come back in printed order. No
clock, file, git or process is read.

Invariants (design INV1 to INV5):
INV1 the asked rows are printed rows, in printed order.
INV2 a yes row with scope locator is asked again when its answer locator is a PATH:LINE in the delta; an id locator is asked again.
INV4 a yes row with scope diff is asked again exactly when the delta touches code or tests (a path that is not a document).
INV5 when an earlier rejection held a danger-floor finding, or the delta cannot be read (None), every printed row is asked.
A printed row whose earlier answer was not yes (no, not-judged, or never answered) is always asked again.

Domain of the inputs: a subject has at most a few dozen printed rows; answers are none or one of yes, no, not-judged; a
locator is a PATH:LINE or an id; the delta is a set of repository-relative paths or None. Tests generate 5 rows, four answer
states, locators from three paths and one id, and deltas of up to four paths.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.delta_paths import touches_code_or_tests
from nwcore.review.locator_format import locator_path
from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.question_scope import QuestionScope


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from nwcore.review.question_row import QuestionRow
    from nwcore.review.review_answer import ReviewAnswer


def round_rows(
    rows: Sequence[QuestionRow],
    answers: Mapping[str, ReviewAnswer],
    changed: frozenset[str] | None,
    floored: bool = False,
) -> tuple[QuestionRow, ...]:
    if floored or changed is None:
        return tuple(rows)
    code_touched = touches_code_or_tests(changed)
    return tuple(
        row for row in rows if _asked(row, answers.get(row.id), changed, code_touched)
    )


def _asked(
    row: QuestionRow,
    earlier: ReviewAnswer | None,
    changed: frozenset[str],
    code_touched: bool,
) -> bool:
    if earlier is None or earlier.answer is not QuestionAnswer.YES:
        return True
    if row.scope is QuestionScope.DIFF:
        return code_touched
    path = locator_path(earlier.locator)
    return path is None or path in changed
