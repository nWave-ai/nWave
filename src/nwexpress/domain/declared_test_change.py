"""One test change a request declares: a path or glob the work expects to change, with the kind of change and its reason.

A line reads GLOB | KIND | REASON. A line whose three parts are not all present is not a declared change, so it is
never built: it declares nothing, and the request verb refuses to write it.
"""

from __future__ import annotations

from dataclasses import dataclass


SEPARATOR = "|"
BULLET = "- "


@dataclass(frozen=True)
class DeclaredTestChange:
    glob: str
    kind: str
    reason: str

    @classmethod
    def parse(cls, line: str) -> DeclaredTestChange | None:
        """The declared change a line states, or None when it has no glob, no kind or no reason."""
        text = line.strip().removeprefix(BULLET).strip()
        parts = [part.strip() for part in text.split(SEPARATOR)]
        if len(parts) != 3 or not all(parts):
            return None
        return cls(*parts)
