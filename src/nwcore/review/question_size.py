"""The size of a change a question applies to: S, M or L. A row names the sizes it is asked in; a row with no sizes column is asked
in every size."""

from __future__ import annotations

from enum import StrEnum


class QuestionSize(StrEnum):
    S = "S"
    M = "M"
    L = "L"
