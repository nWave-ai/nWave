"""The member_has_row predicate: the named member fact is one of the items of the named collection fact."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


def holds(facts: Mapping[str, object], args: tuple[str, ...]) -> bool:
    collection, member = args
    return facts[member] in facts[collection]
