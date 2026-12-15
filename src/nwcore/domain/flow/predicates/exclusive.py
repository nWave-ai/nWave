"""The exclusive predicate: at most one of the named facts holds a value; a collection holds one when it is not empty."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


def holds(facts: Mapping[str, object], args: tuple[str, ...]) -> bool:
    return sum(1 for name in args if facts[name]) <= 1
