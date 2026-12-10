"""Whether a mechanical check also saw the defect a no answer names (ADR-CORE-004 R1, the mechanical field of a finding).

The value is declared by the reviewer; the round line labels it declared. An absent value
reads not-recorded in the metrics, never a check that nobody ran.
"""

from __future__ import annotations

from enum import StrEnum


class AnswerMechanical(StrEnum):
    SEEN = "seen"
    NOT_SEEN = "not-seen"
    NOT_CHECKED = "not-checked"
