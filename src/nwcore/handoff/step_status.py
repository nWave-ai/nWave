"""The status of one due step: how many revisions it has, what still blocks it, and the label the shell prints."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StepStatus:
    step_id: str
    revisions: int
    unmet: tuple[str, ...]

    @property
    def label(self) -> str:
        if self.revisions:
            return "ok"
        if self.unmet:
            return f"blocked(needs {', '.join(self.unmet)})"
        return "pending"
