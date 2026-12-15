"""One row of a flow table as read: the origin that names it in a defect, its position, and the values its readable columns hold.

A row with a defect keeps the values it did read, so the cross-check still sees its other names; a row becomes a declaration
only when the whole pack is free of defects.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TableRow:
    table: str
    origin: str
    index: int
    values: dict[str, Any] = field(default_factory=dict)
