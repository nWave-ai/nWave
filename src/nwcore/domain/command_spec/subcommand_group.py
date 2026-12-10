"""The subcommands of a declared command: the name the chosen subcommand is stored under, the metavar its usage shows, and
the commands themselves in the order their help lists them. A group is always required: a command line must name one."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.command_spec.command_spec import CommandSpec


@dataclass(frozen=True)
class SubcommandGroup:
    dest: str
    metavar: str
    commands: tuple[CommandSpec, ...]
