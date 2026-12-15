"""The kind of the state of a run: awaiting a person, ready for a step, complete, or blocked on the steps still remaining."""

from __future__ import annotations

from enum import Enum


class RunKind(str, Enum):
    AWAITING = "awaiting"
    READY = "ready"
    COMPLETE = "complete"
    BLOCKED = "blocked"
