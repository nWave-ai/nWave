"""The danger floor: the three classes of defect a review finding may block on even when no question covers it (ADR-CORE-004
A29, decided C on 30 Nov 2026): data loss or corruption, a wrong result without a signal, and a security defect. A finding
outside these classes is a note and never blocks."""

from __future__ import annotations

from enum import StrEnum


class DangerFloor(StrEnum):
    LOSS = "loss"
    SILENT_WRONG = "silent-wrong"
    SECURITY = "security"
