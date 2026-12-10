"""The size a delivery declares: which case the declaration falls into, and the sizes to keep.

Pure: it reads no store, clock, file or environment, and writes no words; the caller keeps the refusal text and
the stored declaration. A value that is not a Size is decided UNREADABLE, and a note or id that is not non-empty text
counts as absent, so the decision returns for any value and never compares, tests or represents an argument.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.sizes.size import Size
from nwcore.mode.size_case import SizeCase


def _is_size_or_absent(value: object) -> bool:
    return value is None or isinstance(value, Size)


def _has_text(value: object) -> bool:
    return isinstance(value, str) and value != ""


@dataclass(frozen=True)
class SizeDecision:
    case: SizeCase
    kept: Size | None
    lowered_from: Size | None

    @classmethod
    def decide(
        cls,
        current: object,
        size: object,
        owner_note: object,
        author: object,
    ) -> SizeDecision:
        """The case of declaring size over current (a Size, or None for no declaration). The same size keeps the
        current size; a raise keeps the new size and needs no note; a lowering keeps the new size and names the size it
        lowered from when the owner's note and id are given, and is NEEDS_NOTE otherwise."""
        if not (_is_size_or_absent(current) and isinstance(size, Size)):
            return cls(SizeCase.UNREADABLE, None, None)
        if current is None:
            return cls(SizeCase.FIRST, size, None)
        if size == current:
            return cls(SizeCase.SAME, current, None)
        if size.outranks(current):
            return cls(SizeCase.RAISED, size, None)
        if _has_text(owner_note) and _has_text(author):
            return cls(SizeCase.LOWERED, size, current)
        return cls(SizeCase.NEEDS_NOTE, None, None)
