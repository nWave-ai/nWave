"""Why a verdict is refused: no packet froze the named candidate, the candidate changed, or the policy keeps one verdict."""

from __future__ import annotations

from enum import Enum


class VerdictDefect(Enum):
    NO_PACKET = "no-packet"
    CANDIDATE_CHANGED = "candidate-changed"
    ALREADY_HELD = "already-held"
