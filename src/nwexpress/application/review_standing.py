"""The one derivation of the verdict that the answers and danger-floor findings yield for a candidate.

A recorded accepted close is not enough: a later binding no, a not-judged, or a floor finding changes what the same inputs derive.
The verdict record derives the verdict it writes here, and the close, the status, the summary, the brief, the legacy check and the
board read standing_accepts, which is built on the same function. No other module derives a verdict from review state.
The lists are those of the delivery schema, passed in by the caller (review_questions.lists_of_workspace).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.derive_verdict import derive_verdict
from nwcore.review.derived_verdict import (
    DerivedAccepted,
    DerivedIncomplete,
    DerivedRejected,
)
from nwexpress.application import review_questions


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.review.derived_verdict import DerivedVerdict
    from nwcore.review.question_answerer import QuestionAnswerer
    from nwcore.review.question_list import QuestionList
    from nwcore.review.review_answer import ReviewAnswer


def derive_standing(
    size: str,
    answers: Mapping[str, ReviewAnswer],
    floors: tuple[str, ...],
    lists: tuple[QuestionList, ...],
    *,
    production: bool | None,
) -> DerivedAccepted | DerivedRejected | DerivedIncomplete:
    """The verdict the size's questions of these lists, answered as recorded, and the floor findings derive, for a change that
    holds a production file (production True), holds none (False) or is unknown (None). A size that asks no question derives no
    accepted verdict: the outcome is incomplete, never accepted on no rows."""
    asked = review_questions.asked_rows(size, lists, production=production)
    if not asked:
        return DerivedIncomplete(())
    return derive_verdict(asked, answers, floors)


def derive_rows(
    size: str,
    answerer: QuestionAnswerer,
    answers: Mapping[str, ReviewAnswer],
    lists: tuple[QuestionList, ...],
    *,
    production: bool | None,
) -> DerivedVerdict:
    """The verdict the rows of the answerer that the size asks, in these lists, answered as recorded, derive: the self-review's
    rows (ADR-CORE-004 A5) and the reviewer's rows are derived by this one function. A size that asks no such row derives no
    accepted verdict: the outcome is incomplete, never accepted on no rows."""
    asked = review_questions.asked_rows(size, lists, answerer, production=production)
    if not asked:
        return DerivedIncomplete(())
    return derive_verdict(asked, answers)


def standing_accepts(
    size: str | None,
    answers: Mapping[str, ReviewAnswer],
    floors: tuple[str, ...],
    lists: tuple[QuestionList, ...],
    *,
    production: bool | None,
) -> bool:
    """True when derive_standing derives an accepted review; without a size nothing is derived, so nothing holds."""
    if size is None:
        return False
    return isinstance(
        derive_standing(size, answers, floors, lists, production=production),
        DerivedAccepted,
    )
