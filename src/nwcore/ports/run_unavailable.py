"""The reason a case could not be run: its input could not be written, or its output tree could not be read. A value, never
an exception."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RunUnavailable:
    reason: str
