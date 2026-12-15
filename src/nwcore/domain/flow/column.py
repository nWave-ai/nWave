"""One key of a flow table, declared as data: its value kind, whether it may be absent, its closed choices, and what its value
must name (a declared table's id, a registered cell name, or a member of a record).

A column's name is the field name of the declaration it fills, so a declared row becomes its frozen value without a mapping.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Column:
    name: str
    kind: str = "text"
    optional: bool = False
    choices: tuple[str, ...] = ()
    refers: tuple[str, ...] = ()
    vocabulary: str = ""
    member_of: str = ""
