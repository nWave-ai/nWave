"""The refusal of one call as the shell prints it: its WHAT, WHY and HOW, the optional opt-out line, and the id that decides
the exit code. The tool maps its own refusal to this value; the shell prints it through the one refusal printer."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReportedRefusal:
    what: str
    why: str
    how: str
    refusal_id: str
    opt_out: str | None = None
