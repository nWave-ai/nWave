"""The WIP limit of each size of a project: the most cards of that size the project lets be in doing.

A value is a whole number of at least one. The configuration reader refuses any other value before a WipLimits is
built, and the default of each size belongs to the configuration keys (nwwork), not to this value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


WIP_SIZES: Final = ("L", "M", "S")


@dataclass(frozen=True)
class WipLimits:
    large: int
    medium: int
    small: int

    def limit_for(self, size: str) -> int:
        return {"L": self.large, "M": self.medium, "S": self.small}[size]
