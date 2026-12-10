"""Who answers a question: the independent reviewer or the executor's own self review."""

from __future__ import annotations

from enum import StrEnum


class QuestionAnswerer(StrEnum):
    REVIEWER = "reviewer"
    AUTHOR = "author"
