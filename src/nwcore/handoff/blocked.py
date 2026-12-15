"""The next state when no step is ready and steps remain: the run is blocked on the needs of the first remaining step.

A blocked state names the needs it waits for, so an empty unmet tuple is refused with WHAT, WHY and HOW.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Blocked:
    step_id: str
    unmet: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.unmet:
            raise ValueError(
                f"WHAT: the blocked step '{self.step_id}' names no unmet need. WHY: a blocked state says what the run "
                "waits for, and an empty tuple waits for nothing. HOW: give the unmet needs of the step as a non-empty "
                "tuple, or use Ready when every need of the step is recorded."
            )
