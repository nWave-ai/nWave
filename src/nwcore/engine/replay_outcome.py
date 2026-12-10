"""What a replay did: it replayed a stale step, held stale steps back, or found nothing stale."""

from __future__ import annotations

from enum import StrEnum


class ReplayOutcome(StrEnum):
    REPLAYED = "replayed"
    HELD = "held"
    EMPTY = "empty"
