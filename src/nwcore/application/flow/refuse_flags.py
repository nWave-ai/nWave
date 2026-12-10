"""Decides which provided flags a recipe refuses, and which admitted required flag is missing, over plain values.

The caller names the flags in the order the refusals list them and the set the caller gathers itself; the decision words
no refusal. An empty result admits.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.flow.flag_refusal import FlagRefusal


if TYPE_CHECKING:
    from collections.abc import Sequence


def refused_flags(
    order: Sequence[str],
    admitted: frozenset[str],
    provided: frozenset[str],
    gathered: frozenset[str],
) -> tuple[FlagRefusal, ...]:
    return tuple(
        FlagRefusal(name, name in gathered)
        for name in order
        if name in provided and name not in admitted
    )


def missing_required_flag(
    name: str,
    admitted: frozenset[str],
    provided: frozenset[str],
    optional: Sequence[str],
) -> bool:
    return name in admitted and name not in provided and name not in optional
