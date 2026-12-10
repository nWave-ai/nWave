"""One declared command: its name and help, its own arguments in the order they are shown, and the subcommands it holds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.command_spec.argument_spec import ArgumentSpec
    from nwcore.domain.command_spec.subcommand_group import SubcommandGroup


@dataclass(frozen=True)
class CommandSpec:
    name: str
    help: str | None = None
    description: str | None = None
    raw_description: bool = False
    arguments: tuple[ArgumentSpec, ...] = ()
    subcommands: SubcommandGroup | None = None
