"""When a question row applies to a change. A row with the column applies = "production" is asked only for a change that holds
a production file; a row without the column applies to every change."""

from __future__ import annotations

from enum import StrEnum


class QuestionApplies(StrEnum):
    PRODUCTION = "production"
