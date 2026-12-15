"""What a no answer must carry: a reproduction of wrong behaviour (case), the name of a missing item (absence), or a locator
with expected and observed (reading)."""

from __future__ import annotations

from enum import StrEnum


class QuestionProof(StrEnum):
    CASE = "case"
    ABSENCE = "absence"
    READING = "reading"
