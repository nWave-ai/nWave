"""One run of a case as a review saw it: the recorded run, and the reason when it could not start or finish."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


@dataclass(frozen=True)
class Observation:
    run: Mapping[str, Any]
    problem: str | None

    @property
    def passed(self) -> bool:
        return self.problem is None and self.run.get("exit_code") == 0

    def describe(self) -> str:
        return self.problem or f"exited {self.run.get('exit_code')}"
