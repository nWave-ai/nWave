"""The words of the size command: the HOW of a bad size and the refusal of a lowering that lacks the owner's note and id.

The declaration and its lowering rules are nwcore's (nwcore.mode.size_declaration). This module names nwexpress's own
command in the words, and raises its refusal type with them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.mode.size_declaration import SizeDeclaration
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size


SIZE_HOW = "declare one of the three sizes, for example: nwexpress work set --size M --why '<one sentence>'"


def declare_size(
    current: SizeDeclaration | None,
    size: Size,
    motivation: str,
    *,
    owner_note: str | None = None,
    author: str | None = None,
) -> SizeDeclaration:
    """The declaration the size command makes; a lowering without the owner's note and id is refused with nwexpress's words."""
    return SizeDeclaration.declare(
        current,
        size,
        motivation,
        refusal=_lowering_refusal,
        lowering_how=_lowering_how,
        owner_note=owner_note,
        author=author,
    )


def _lowering_refusal(what: str, why: str, how: str) -> Refusal:
    """The refusal of a size lowering: an input that lacks the owner's note and id (PART_INVALID)."""
    return Refusal(refusal_id=RefusalId.PART_INVALID, what=what, why=why, how=how)


def _lowering_how(size: Size) -> str:
    return (
        f"nwexpress work set --size {size} --why '<one sentence>' "
        "--owner-note '<the owner's note>' --author '<the owner's id>'"
    )
