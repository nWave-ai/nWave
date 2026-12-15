"""One command record: its program, verb and action, synopsis, arguments, refusals, worked examples and the configuration keys its view reads."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.command_catalog.argument import Argument


@dataclass(frozen=True)
class Command:
    program: str
    verb: str
    action: str | None
    synopsis: str
    arguments: tuple[Argument, ...]
    refusals: tuple[tuple[str, str], ...]
    example: str
    earlier_examples: tuple[str, ...] = ()
    reads: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        return self.verb if self.action is None else f"{self.verb} {self.action}"

    @property
    def summary(self) -> str:
        return f"{self.program} {self.name}  {self.synopsis}"
