"""What a check hands to the next: the commands, sentences and warnings gathered so far.

Every field is stored frozen by freeze, which admits only a closed set of exact builtin types: a value is admitted only
as plain builtin data (None, bool, int, float, complex, str or bytes) or as a tuple, frozenset or read-only mapping of
admitted values, and any other value is refused with a TypeError at construction. A check builds a new carry to hand on.
"""

from dataclasses import dataclass

from nwcore.checks.freeze import freeze


@dataclass(frozen=True)
class Carry:
    commands: tuple[str, ...] = ()
    sentences: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "commands", freeze(self.commands))
        object.__setattr__(self, "sentences", freeze(self.sentences))
        object.__setattr__(self, "warnings", freeze(self.warnings))
