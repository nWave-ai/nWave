"""Who corrects a no answer: the product owner, the design, the oracle, or the implementation (the owners a finding names)."""

from __future__ import annotations

from enum import StrEnum


class QuestionOwner(StrEnum):
    PRODUCT = "product"
    DESIGN = "design"
    ORACLE = "oracle"
    IMPLEMENTATION = "implementation"
