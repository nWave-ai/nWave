"""The facts a check reads: each name with the state it was found in, in the order given.

Each state (FactValue, FactMissing, FactUnverifiable) froze its own value at construction, so the entries are stored as a
tuple of pairs and the states are not frozen again: a FactValue holding a mapping is not hashable and must not be refused here.
A judge reads a fact through value(name), which returns the value of a FactValue and raises for any other state.
"""

from dataclasses import dataclass

from nwcore.checks.fact_missing import FactMissing
from nwcore.checks.fact_unverifiable import FactUnverifiable
from nwcore.checks.fact_value import FactValue


@dataclass(frozen=True)
class Facts:
    entries: tuple[tuple[str, FactValue | FactMissing | FactUnverifiable], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "entries", tuple(tuple(entry) for entry in self.entries)
        )

    def value(self, name: str) -> object:
        """The value of the fact with that name. A missing, unverifiable or absent fact raises, naming the fact and its state:
        a default would let a judge decide on a fact that nobody read."""
        for key, state in self.entries:
            if key != name:
                continue
            if isinstance(state, FactValue):
                return state.value
            state_name = "missing" if isinstance(state, FactMissing) else "unverifiable"
            raise ValueError(
                f"WHAT: the fact '{name}' is {state_name}: {state.reason}. "
                "WHY: a judge decides on the facts the record read, and a default would decide on a fact nobody read. "
                f"HOW: give the judge a fact that was read, or stop the judge from reading '{name}'."
            )
        raise ValueError(
            f"WHAT: the fact '{name}' is absent. "
            "WHY: the judge reads it to decide, and no entry of the facts has that name. "
            f"HOW: build the facts with every fact the judge reads, including '{name}'."
        )
