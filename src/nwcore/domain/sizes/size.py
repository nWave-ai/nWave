"""The size of a delivery: S, M or L. A step names the sizes it is due in; nothing else is a size.

A text enumeration: a size is equal to its label, as the legacy size was a string, so every comparison with the text holds.
"""

from __future__ import annotations

from enum import StrEnum

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


class Size(StrEnum):
    S = "S"
    M = "M"
    L = "L"

    @classmethod
    def _missing_(cls, value: object) -> Size:
        """Size(label) for a label that is not S, M or L raises the legacy ValueError, which a stored record reads."""
        names = ", ".join(member.value for member in cls)
        raise ValueError(f"size '{value}' is not one of {names}")

    @classmethod
    def parse(cls, text: str, *, how: str) -> Built[Size] | Refused:
        """The size a command or a workflow names; any other text is refused with the three sizes named and the HOW its caller gives."""
        if text in tuple(member.value for member in cls):
            return Built(cls(text))
        return refuse(
            f"'{text}' is not a size: a delivery is size S, M or L",
            "the size decides which steps are due; any other value would decide nothing",
            how,
        )

    @classmethod
    def implicit(cls) -> Size:
        """The size a workflow without sizes runs: every step, as size L did before sizes."""
        return cls.L

    @property
    def label(self) -> str:
        return self.value

    @property
    def rank(self) -> int:
        return list(type(self)).index(self)

    def outranks(self, other: Size | str) -> bool:
        return self.rank > Size(other).rank
