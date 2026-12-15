"""One answer to one review question: the row a review record keeps per question, one per id (ADR-CORE-004 A3).

Each text field is None when the answer does not carry it. A no carries expected and observed, a not-judged carries a reason,
a case row's no carries the red command that fails on the candidate. The type holds no rule: check_answer decides what is
refused.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.answer_mechanical import AnswerMechanical
    from nwcore.review.answer_stage import AnswerStage
    from nwcore.review.question_answer import QuestionAnswer


@dataclass(frozen=True)
class ReviewAnswer:
    question: str
    answer: QuestionAnswer | None
    locator: str | None = None
    expected: str | None = None
    observed: str | None = None
    red: str | None = None
    reason: str | None = None
    remediation: str | None = None
    stage: AnswerStage | None = None
    mechanical: AnswerMechanical | None = None
    kind: str | None = None
