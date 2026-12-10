"""The present predicate: the named fact holds a value, that is, it is neither absent nor false."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


def holds(facts: Mapping[str, object], args: tuple[str, ...]) -> bool:
    (name,) = args
    value = facts[name]
    return value is not None and value is not False
