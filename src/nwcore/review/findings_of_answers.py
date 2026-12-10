"""The findings of a review: one per no answer, in the order the questions were asked (ADR-CORE-004 A3, A4).

Pure: the asked rows and the answers go in, the findings come out. A yes and a not-judged are not findings; an advisory no
is a finding too, because the owner reads it, even though the verdict only notes it. The owner is the owner of the question,
never a value the reviewer typed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.answer_finding import AnswerFinding
from nwcore.review.question_answer import QuestionAnswer


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from nwcore.review.question_row import QuestionRow
    from nwcore.review.review_answer import ReviewAnswer


def findings_of_answers(
    asked: Sequence[QuestionRow], answers: Mapping[str, ReviewAnswer]
) -> tuple[AnswerFinding, ...]:
    return tuple(
        AnswerFinding(
            question=row.id,
            owner=row.owner.value,
            locator=answers[row.id].locator or "",
            obligation=row.text,
            observation=_observation(answers[row.id]),
            remediation=answers[row.id].remediation or "",
        )
        for row in asked
        if row.id in answers and answers[row.id].answer is QuestionAnswer.NO
    )


def _observation(answer: ReviewAnswer) -> str:
    return f"expected: {answer.expected or ''}; observed: {answer.observed or ''}"
