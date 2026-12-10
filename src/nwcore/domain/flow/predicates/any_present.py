"""The any_present predicate: at least one of the named facts holds a value, that is, is neither absent nor false."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


def holds(facts: Mapping[str, object], args: tuple[str, ...]) -> bool:
    return any(facts[name] is not None and facts[name] is not False for name in args)
