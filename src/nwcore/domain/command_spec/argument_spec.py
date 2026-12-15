"""One argument of a declared command: the flags it is given under and the options its parser reads for it.

A value, not a parser: the shell adapter turns it into an argparse argument. A field left at None means the option is not
given, which is what argparse reads when it is not passed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True)
class ArgumentSpec:
    flags: tuple[str, ...]
    help: str | None = None
    required: bool = False
    default: object = None
    choices: tuple[str, ...] | None = None
    action: str | None = None
    value_type: Callable[[str], object] | None = None
    metavar: str | None = None
