"""The closed list of defects an answer can carry; check_answer returns one defect per kind found in the answer."""

from __future__ import annotations

from enum import StrEnum


class AnswerDefectKind(StrEnum):
    UNKNOWN_QUESTION = "unknown-question"
    LOCATOR_MALFORMED = "locator-malformed"
    NO_EXPECTED = "no-expected"
    NO_OBSERVED = "no-observed"
    NOT_JUDGED_REASON = "not-judged-reason"
    CASE_RED_MISSING = "case-red-missing"
    ABSENCE_RED_FORBIDDEN = "absence-red-forbidden"
    READING_RED_FORBIDDEN = "reading-red-forbidden"
