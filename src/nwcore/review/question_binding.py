"""How a question binds a review: a no blocks it (B), or a no is a capped note that never blocks (A)."""

from __future__ import annotations

from enum import StrEnum


class QuestionBinding(StrEnum):
    BLOCKING = "B"
    ADVISORY = "A"
