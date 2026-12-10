"""The answer a reviewer gives one review question: yes (satisfied), no (the row does not hold) or not-judged (the evidence the
route requires is absent, named in the reason)."""

from __future__ import annotations

from enum import StrEnum


class QuestionAnswer(StrEnum):
    YES = "yes"
    NO = "no"
    NOT_JUDGED = "not-judged"
