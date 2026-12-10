"""A check: an id, the order it runs in, and a run from its context to a built outcome or to a refusal.

The order is an int. Any other order is a programming error: it raises TypeError when the check is made, before any
sequence is run, so no sorting ever meets mixed types. It is not a refusal, and nwcore names it, never a result.
"""

from collections.abc import Callable
from dataclasses import dataclass

from nwcore.checks.check_context import CheckContext
from nwcore.checks.outcome import Outcome
from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class Check:
    id: str
    order: int
    run: Callable[[CheckContext], Built[Outcome] | Refused]

    def __post_init__(self) -> None:
        if isinstance(self.order, bool) or not isinstance(self.order, int):
            raise TypeError(
                f"WHAT: check {self.id!r} has order {self.order!r} of type {type(self.order).__name__}. "
                "WHY: checks run in the order of an integer, and values of mixed types cannot be sorted. "
                "HOW: give the check an int order such as 1, 2 or 3."
            )
