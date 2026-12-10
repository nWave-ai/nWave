"""The decisions of `nwexpress work set`: the size its words name, and the line the verb prints for the declaration it makes.

The decisions are pure: they take the words and the facts the shell read, and return the size or the line, or refuse.
The reads and the write live in nwexpress.infrastructure.size_verb.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.mode import Size
from nwexpress.domain.engine_outcome import unwrap
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.size_declaration_words import SIZE_HOW


if TYPE_CHECKING:
    from nwexpress.application.how_line import HowLine
    from nwexpress.domain.size_declaration_words import SizeDeclaration


def declared_size(sized: bool, size_text: str, why: str, how: HowLine) -> Size:
    """The size a declaration names. Refuses a schema that declares no sizes, a size it cannot read, and an empty reason."""
    if not sized:
        raise Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what="this schema declares no sizes, so every step is due and there is no size to declare",
            why="a size decides which steps are due; a delivery made from this schema runs every step",
            how=how.command("next", *how.run_args()),
        )
    size = unwrap(Size.parse(size_text, how=SIZE_HOW), RefusalId.PART_INVALID)
    if not why.strip():
        raise Refusal(
            refusal_id=RefusalId.MISSING_FACT,
            what="the size is given no motivation",
            why="the declared size is kept with the sentence that motivates it, so the record says why this size",
            how=how.command(
                "work",
                "set",
                *how.run_args(),
                "--size",
                size.label,
                "--why",
                "<one sentence>",
            ),
        )
    return size


def declaration_line(
    current: SizeDeclaration | None, declaration: SizeDeclaration, size: Size
) -> str:
    """The line `work set` prints for the declaration it made, or for the size that was already declared."""
    if declaration is current:
        return f"size {size} is already declared: nothing new was written"
    if current is None:
        verb = "declared"
    elif size.outranks(current.size):
        verb = "raised"
    else:
        verb = "lowered"
    return f"{verb} size: {declaration.describe()}"
