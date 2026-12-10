"""A declared mask: a pattern in the observed text that two runs may differ by, replaced by a fixed token on both sides."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Mask:
    name: str
    reason: str
    pattern: str
    replacement: str

    def apply(self, text: str) -> str:
        return re.sub(self.pattern, lambda _match: self.replacement, text)
