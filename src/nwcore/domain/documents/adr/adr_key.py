from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class AdrKey:
    prefix: str
    number: int

    @property
    def text(self):
        return f"{self.prefix + '-' if self.prefix else ''}{self.number:03d}"

    @staticmethod
    def parse(text: str) -> AdrKey | None:
        """The key a recorded key text names; None when the text is not a key's spelling."""
        prefix, _, digits = text.rpartition("-")
        if not digits.isdecimal() or len(digits) < 3:
            return None
        return AdrKey(prefix, int(digits))
