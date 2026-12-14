"""The answers of a stored review record, one per question id."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.review.answer_mechanical import AnswerMechanical
from nwcore.review.answer_stage import AnswerStage
from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.review_answer import ReviewAnswer


if TYPE_CHECKING:
    from collections.abc import Mapping


def answers_of(record: Mapping[str, Any]) -> dict[str, ReviewAnswer]:
    """The answers of a review record, one per question id, read from its stored rows."""
    return {
        question: ReviewAnswer(
            question=question,
            answer=QuestionAnswer(row["answer"]),
            locator=row.get("locator"),
            expected=row.get("expected"),
            observed=row.get("observed"),
            red=row.get("red"),
            reason=row.get("reason"),
            remediation=row.get("remediation"),
            stage=AnswerStage(row["stage"]) if row.get("stage") else None,
            mechanical=AnswerMechanical(row["mechanical"])
            if row.get("mechanical")
            else None,
            kind=row.get("answer_kind") or None,
        )
        for question, row in record.get("answers", {}).items()
    }
