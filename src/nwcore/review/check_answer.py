"""Every defect one answer carries, in one pass (ADR-CORE-004 A3). Pure: the rows the prompt printed for this subject and size
are passed in, and no answer is refused for a reason this function does not check.

The checks, in the order they are reported: the id is one the prompt printed; the locator is present and well formed; a no
carries expected and observed; a not-judged carries a reason; a row whose proof is case needs red on a no; an absence row
carries no red, because an absence has no counterexample. Checks that need the row run only when the id is printed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.answer_defect import AnswerDefect
from nwcore.review.answer_defect_kind import AnswerDefectKind
from nwcore.review.locator_format import locator_is_well_formed
from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.question_proof import QuestionProof


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.review.question_row import QuestionRow
    from nwcore.review.review_answer import ReviewAnswer


def _blank(text: str | None) -> bool:
    return text is None or not text.strip()


def check_answer(
    answer: ReviewAnswer, printed: Mapping[str, QuestionRow]
) -> tuple[AnswerDefect, ...]:
    row = printed.get(answer.question)
    defects: list[AnswerDefect] = []
    if row is None:
        defects.append(
            AnswerDefect(
                AnswerDefectKind.UNKNOWN_QUESTION,
                answer.question,
                f"UnknownQuestion: {answer.question}",
                "The id is not in the list the prompt printed for this subject and size, so no answer can be recorded for it.",
                "Answer one of the ids the prompt printed for this subject and size.",
            )
        )
    if not locator_is_well_formed(answer.locator):
        defects.append(
            AnswerDefect(
                AnswerDefectKind.LOCATOR_MALFORMED,
                answer.question,
                f"LocatorMalformed: {answer.question}",
                "Every answer cites a locator: PATH:LINE, or a promise, scenario or ADR row id. The locator given is blank or has another shape.",
                "Give the locator as PATH:LINE with a positive line, or as the id of the promise, scenario or ADR row.",
            )
        )
    if answer.answer is QuestionAnswer.NO:
        if _blank(answer.expected):
            defects.append(
                _missing(
                    answer.question,
                    "NoExpected",
                    AnswerDefectKind.NO_EXPECTED,
                    "expected",
                )
            )
        if _blank(answer.observed):
            defects.append(
                _missing(
                    answer.question,
                    "NoObserved",
                    AnswerDefectKind.NO_OBSERVED,
                    "observed",
                )
            )
    if answer.answer is QuestionAnswer.NOT_JUDGED and _blank(answer.reason):
        defects.append(
            AnswerDefect(
                AnswerDefectKind.NOT_JUDGED_REASON,
                answer.question,
                f"NotJudgedReason: {answer.question}",
                "A not-judged answer names the evidence the route requires that is absent; no reason was given.",
                "Give the missing evidence as the reason, and answer again when the owner supplies it.",
            )
        )
    if row is not None:
        defects.extend(_red_defects(answer, row))
    return tuple(defects)


def _red_defects(answer: ReviewAnswer, row: QuestionRow) -> tuple[AnswerDefect, ...]:
    if row.proof is QuestionProof.ABSENCE and not _blank(answer.red):
        return (
            AnswerDefect(
                AnswerDefectKind.ABSENCE_RED_FORBIDDEN,
                answer.question,
                f"AbsenceRedForbidden: {answer.question}",
                "This question asks about an absence, and an absence has no executable counterexample, so a red command does not apply.",
                "Drop the red command; name the missing item as the observed text.",
            ),
        )
    if row.proof is QuestionProof.READING and not _blank(answer.red):
        return (
            AnswerDefect(
                AnswerDefectKind.READING_RED_FORBIDDEN,
                answer.question,
                f"ReadingRedForbidden: {answer.question}",
                "This question asks the reviewer to read the candidate, and no command runs for a reading question, so a red command would prove nothing and is not run.",
                "Drop the red command; give the expected and observed text and the locator of the line that shows it.",
            ),
        )
    if (
        row.proof is QuestionProof.CASE
        and answer.answer is QuestionAnswer.NO
        and _blank(answer.red)
    ):
        return (
            AnswerDefect(
                AnswerDefectKind.CASE_RED_MISSING,
                answer.question,
                f"CaseRedMissing: {answer.question}",
                "This question claims wrong behaviour, so a no carries a red command that fails on the candidate; none was given.",
                "Give one red command, run without a shell, that fails on the candidate and proves the wrong behaviour.",
            ),
        )
    return ()


def _missing(question, name, kind, field_name):
    return AnswerDefect(
        kind,
        question,
        f"{name}: {question}",
        f"A no answer must state what is expected and what is observed; {field_name} is blank.",
        f"Give the {field_name} text of the row, the observation that shows the row does not hold.",
    )
