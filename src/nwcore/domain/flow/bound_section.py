"""One section of a bound projection: its heading, the record member it prints, that member's schema and the core that prints it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BoundSection:
    heading: str | None
    pick: str
    spec: Any
    core: Any
