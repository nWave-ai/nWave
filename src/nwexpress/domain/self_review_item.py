"""One self-review item, read into the shared answer form (ADR-CORE-004 A3): 'ID: yes - evidence' or 'ID: no - reason'.

A yes is satisfied and carries its evidence, a PATH:LINE for a row whose proof is reading; a no refuses the record. Every other
word is refused by parse_item, so the retired words pass, fixed and n/a are unknown words.
"""

from __future__ import annotations

from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.review_answer import ReviewAnswer


SEPARATOR = " - "
NOT_AN_ANSWER = (
    "the answer is 'yes - evidence' or 'no - reason', and no other word is an answer"
)


def parse_item(item: str) -> ReviewAnswer:
    """Read 'ID: yes - evidence' or 'ID: no - reason' into a ReviewAnswer. Raises ValueError with the reason it is not an answer."""
    identifier, _, body = item.partition(":")
    head = body.strip().split(SEPARATOR, 1)[0]
    word = head.split(":", 1)[0].strip()
    if word == QuestionAnswer.YES.value:
        answer = QuestionAnswer.YES
    elif word == QuestionAnswer.NO.value:
        answer = QuestionAnswer.NO
    else:
        raise ValueError(NOT_AN_ANSWER)
    evidence = body.strip().partition(SEPARATOR)[2].strip()
    return ReviewAnswer(
        question=identifier.strip(), answer=answer, locator=evidence or None
    )
