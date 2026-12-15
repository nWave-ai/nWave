"""A named template text and the placeholder syntax it is written in."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.binding.syntax import Syntax


@dataclass(frozen=True)
class Template:
    """The name the defects of a template are reported under, its text, and the syntax the text uses."""

    name: str
    text: str
    syntax: Syntax
