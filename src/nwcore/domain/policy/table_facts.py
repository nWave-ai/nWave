"""Pure facts about the values of one table: text, name lists, unknown keys, repeated names and undeclared names."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


def is_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_name_list(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def unknown_keys(table: Mapping, allowed: Iterable[str]) -> list[str]:
    return sorted(set(table) - set(allowed))


def minimum_is_valid(minimum) -> bool:
    return type(minimum) is int and minimum >= 0


def duplicated_items(asks: list[str]) -> list[str]:
    return sorted({item for item in asks if asks.count(item) > 1})


def undeclared_items(asks: list[str], members: Mapping) -> list[str]:
    return [item for item in asks if item not in members]
