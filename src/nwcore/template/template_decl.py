"""A declared template: its id, the placeholder syntax of its text, its holes, and its appendix ids in declared order.

Only declare builds one; its checks are what make the declaration's names and appendix ids unambiguous.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.binding.syntax import Syntax
    from nwcore.template.hole import Hole


@dataclass(frozen=True)
class TemplateDecl:
    id: str
    syntax: Syntax
    holes: tuple[Hole, ...]
    appendices: tuple[str, ...]

    @property
    def names(self) -> frozenset[str]:
        return frozenset(hole.name for hole in self.holes)
