"""The outcome of a run that no check refused: the values in return order, the warnings in order, the carry handed on and
the writes the checks declared. The writes are declared data; nothing here performs them. Stored frozen: see freeze."""

from dataclasses import dataclass, field

from nwcore.checks.carry import Carry
from nwcore.checks.freeze import freeze


@dataclass(frozen=True)
class Outcome:
    values: tuple[tuple[str, object], ...] = ()
    warnings: tuple[str, ...] = ()
    carry: Carry = field(default_factory=Carry)
    writes: tuple[object, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", freeze(self.values))
        object.__setattr__(self, "warnings", freeze(self.warnings))
        object.__setattr__(self, "writes", freeze(self.writes))
