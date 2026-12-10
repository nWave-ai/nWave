"""A fact that was read and holds its value. The value is stored frozen: see freeze."""

from dataclasses import dataclass

from nwcore.checks.freeze import freeze


@dataclass(frozen=True)
class FactValue:
    value: object

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", freeze(self.value))
