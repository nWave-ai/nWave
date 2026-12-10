"""The verdict of a review, derived from its answers by the table of ADR-CORE-004 A4 and A27. Pure: the asked rows, the answers
and the floors are passed in; no clock, file or process is read, and the verdict is never a parameter.

Precedence, first match wins:
1. an asked row has no answer: Incomplete (no round is counted);
2. a binding row is answered no: Rejected;
3. an open danger-floor finding (floors, ADR-CORE-004 A29) blocks: Rejected, with its id after the blocking questions;
4. otherwise Accepted, the binding yes answers with their locators, and the advisory no rows as notes.

A binding row answered not-judged (its reason is required by check_answer) blocks nothing and keeps no review open: its id is
carried as unverified on the Accepted and the Rejected verdict, so the third state reaches the aggregate and is never read as
a yes. An advisory row answered not-judged blocks nothing and is not a note; the table names only the blocking and advisory no.
Answers for ids that were not asked are ignored here; check_answer refuses them before they are recorded.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.derived_verdict import (
    DerivedAccepted,
    DerivedIncomplete,
    DerivedRejected,
)
from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.question_binding import QuestionBinding


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from nwcore.review.derived_verdict import DerivedVerdict
    from nwcore.review.question_row import QuestionRow
    from nwcore.review.review_answer import ReviewAnswer


def derive_verdict(
    asked: Sequence[QuestionRow],
    answers: Mapping[str, ReviewAnswer],
    floors: tuple[str, ...] = (),
) -> DerivedVerdict:
    missing = tuple(row.id for row in asked if row.id not in answers)
    if missing:
        return DerivedIncomplete(missing)
    unverified = tuple(
        row.id
        for row in asked
        if row.binding is QuestionBinding.BLOCKING
        and answers[row.id].answer is QuestionAnswer.NOT_JUDGED
    )
    notes = tuple(
        row.id
        for row in asked
        if row.binding is QuestionBinding.ADVISORY
        and answers[row.id].answer is QuestionAnswer.NO
    )
    blocking = tuple(
        row.id
        for row in asked
        if row.binding is QuestionBinding.BLOCKING
        and answers[row.id].answer is QuestionAnswer.NO
    )
    blocking = (*blocking, *floors)
    if blocking:
        return DerivedRejected(blocking, notes, unverified)
    satisfied = tuple(
        answers[row.id]
        for row in asked
        if row.binding is QuestionBinding.BLOCKING
        and answers[row.id].answer is QuestionAnswer.YES
    )
    return DerivedAccepted(satisfied, notes, unverified)
