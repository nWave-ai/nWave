"""The question lists of review questions: one per reviewer perspective (requirements, architecture, tests, code and examine),
and the refactor list a refactoring delivery is reviewed by."""

from __future__ import annotations

from enum import StrEnum


class QuestionList(StrEnum):
    REQUIREMENTS = "requirements"
    ARCHITECTURE = "architecture"
    TESTS = "tests"
    CODE = "code"
    EXAMINE = "examine"
    REFACTOR = "refactor"
    FIX = "fix"
