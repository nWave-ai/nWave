"""One defect of one answer, with the WHAT, WHY and HOW a refusal states. The question id names the answer that carries it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.answer_defect_kind import AnswerDefectKind


@dataclass(frozen=True)
class AnswerDefect:
    kind: AnswerDefectKind
    question: str
    what: str
    why: str
    how: str
