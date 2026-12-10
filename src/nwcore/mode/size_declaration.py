"""The size a delivery declares, with its motivation. A lowering keeps the owner's note and the owner's id.

The decision is nwcore's (SizeDecision); this class holds the declaration it makes and its stored form. The words a
refused lowering says are the tool's: the caller passes the refusal factory and the HOW that names its own command.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.sizes.size import Size
from nwcore.mode.size_case import SizeCase
from nwcore.mode.size_decision import SizeDecision


if TYPE_CHECKING:
    from collections.abc import Callable


class SizeDeclaration:
    """A size and the sentence that motivates it. When the size was lowered, the note and author of the owner are kept."""

    def __init__(
        self,
        size: Size,
        motivation: str,
        *,
        lowered_from: Size | None = None,
        owner_note: str | None = None,
        author: str | None = None,
    ) -> None:
        if not motivation.strip():
            raise ValueError("a size declaration needs its motivation")
        if lowered_from is not None and not (owner_note and author):
            raise ValueError("a lowered size needs the owner's note and the owner's id")
        self.size = size
        self.motivation = motivation.strip()
        self.lowered_from = lowered_from
        self.owner_note = owner_note
        self.author = author

    @classmethod
    def declare(  # noqa: PLR0913 - each value is a declared caller decision: the current declaration, the size, the motivation, the owner's note and id, and the refusal words
        cls,
        current: SizeDeclaration | None,
        size: Size,
        motivation: str,
        *,
        refusal: Callable[[str, str, str], BaseException],
        lowering_how: Callable[[Size], str],
        owner_note: str | None = None,
        author: str | None = None,
    ) -> SizeDeclaration:
        """The declaration a size command makes. The same size as now returns the current declaration unchanged;
        a lowering without the owner's note and id is refused with lowering_how(size) as its HOW, and a raise needs no note."""
        decision = SizeDecision.decide(
            None if current is None else current.size, size, owner_note, author
        )
        if decision.case is SizeCase.SAME:
            return current
        if decision.case is SizeCase.NEEDS_NOTE:
            raise refusal(
                f"lowering the size from {current.size} to {size} needs an owner note and the owner's id",
                "a smaller size drops steps the larger one made due, so only the owner may accept that in writing",
                lowering_how(size),
            )
        if decision.case is SizeCase.UNREADABLE:
            raise TypeError(
                "a size declaration takes a Size and the current declaration or none"
            )
        if decision.case is SizeCase.LOWERED:
            return cls(
                size,
                motivation,
                lowered_from=decision.lowered_from,
                owner_note=owner_note,
                author=author,
            )
        return cls(size, motivation)

    def describe(self) -> str:
        """The one line the status shows: the size, the motivation, and for a lowering the note and its author."""
        line = f"{self.size} - {self.motivation}"
        if self.lowered_from is None:
            return line
        return f"{line} (lowered from {self.lowered_from} by {self.author}: {self.owner_note})"

    def to_dict(self) -> dict[str, Any]:
        return {
            "size": self.size.label,
            "motivation": self.motivation,
            "lowered_from": None
            if self.lowered_from is None
            else self.lowered_from.label,
            "owner_note": self.owner_note,
            "author": self.author,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SizeDeclaration:
        lowered = data.get("lowered_from")
        return cls(
            _stored_size(data["size"]),
            data["motivation"],
            lowered_from=None if lowered is None else _stored_size(lowered),
            owner_note=data.get("owner_note"),
            author=data.get("author"),
        )


def _stored_size(label: str) -> Size:
    """The size a stored declaration names; a corrupt label raises the engine's ValueError with the legacy text."""
    return Size(label)
