"""The case a size declaration falls into: the first declaration, the same size, a raise, an accepted lowering, a lowering
that needs the owner's note and id, or an input the policy cannot read."""

from __future__ import annotations

from enum import StrEnum


class SizeCase(StrEnum):
    FIRST = "first"
    SAME = "same"
    RAISED = "raised"
    LOWERED = "lowered"
    NEEDS_NOTE = "needs-note"
    UNREADABLE = "unreadable"
