"""The outputs of one publication could not all be written: the paths not written and the reason the adapter gives. Nothing is raised."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OutputsWriteFailed:
    unwritten: tuple[str, ...]
    reason: str
