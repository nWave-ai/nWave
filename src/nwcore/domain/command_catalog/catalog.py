"""A read command catalog: its named arguments, refusals and groups, and its command and examination records in order."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.command_catalog.argument import Argument
    from nwcore.domain.command_catalog.command import Command


@dataclass(frozen=True)
class Catalog:
    arguments: Mapping[str, Argument]
    refusals: Mapping[str, tuple[str, str]]
    groups: Mapping[str, tuple]
    commands: tuple[Command, ...]
    examinations: tuple[Command, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "arguments", MappingProxyType(dict(self.arguments)))
        object.__setattr__(self, "refusals", MappingProxyType(dict(self.refusals)))
        object.__setattr__(
            self,
            "groups",
            MappingProxyType(
                {name: tuple(items) for name, items in self.groups.items()}
            ),
        )

    def argument(self, name: str) -> Argument:
        return self.arguments[name]

    def refusal(self, name: str) -> tuple[str, str]:
        return self.refusals[name]

    def group(self, name: str) -> tuple:
        return self.groups[name]
