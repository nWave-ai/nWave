"""A problem the harness reports: what failed, why it matters, and how to fix it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    what: str
    why: str
    how: str

    def render(self) -> str:
        return f"WHAT: {self.what}\nWHY: {self.why}\nHOW: {self.how}"
