"""The equals predicate: the two named facts hold equal values."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


def holds(facts: Mapping[str, object], args: tuple[str, ...]) -> bool:
    left, right = args
    return facts[left] == facts[right]
