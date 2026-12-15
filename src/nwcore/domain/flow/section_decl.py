"""One [[section]] row of a flow pack: one part of a projection, in its order, with its heading, the record member it prints and
the named core that prints it.

A section without a heading prints its body alone. A section without a core prints its member with the field printer.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SectionDecl:
    projection: str
    order: int
    heading: str | None
    pick: str
    core: str | None
