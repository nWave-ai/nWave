"""Where a no answer was found: in its review, at a gate after it, or by a person (ADR-CORE-004 R1, the stage of a finding).

A stage is declared by whoever records the no. A review records review; a defect found after the close belongs to the next
record of its subject with the stage that found it, which is the escape the round line counts.
"""

from __future__ import annotations

from enum import StrEnum


class AnswerStage(StrEnum):
    REVIEW = "review"
    GATE = "gate"
    PERSON = "person"
