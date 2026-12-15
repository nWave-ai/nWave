"""The domain of a question, which decides when it is asked again on a delta: its locator (reopened when that locator changes)
or the diff (reopened whenever the delta touches code or tests)."""

from __future__ import annotations

from enum import StrEnum


class QuestionScope(StrEnum):
    LOCATOR = "locator"
    DIFF = "diff"
