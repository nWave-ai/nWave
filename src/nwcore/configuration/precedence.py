"""The value in effect for a key: the scope tier, then the repository, then the global file, then the declared default.

A tier that is unusable blocks the key: its value is then unknown (None from resolve_value), never the default,
because the default would hide a file the owner must repair.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration.configuration import Configuration
from nwcore.configuration.tiers import PRECEDENCE


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.configuration.configuration_mode import ConfigurationMode
    from nwcore.configuration.tier_reading import TierReading


FOUND = "found"
ABSENT = "absent"
BLOCKED = "blocked"


def _highest_first(readings: Iterable[TierReading]) -> list[TierReading]:
    return sorted(readings, key=lambda reading: PRECEDENCE.index(reading.tier))


def _lookup(readings: Iterable[TierReading], name: str) -> tuple[str, object]:
    for reading in _highest_first(readings):
        if reading.unknown:
            return BLOCKED, None
        if name in reading.values:
            return FOUND, reading.values[name]
    return ABSENT, None


def resolve_value(
    readings: Iterable[TierReading], name: str, default: object
) -> object:
    state, value = _lookup(readings, name)
    if state == FOUND:
        return value
    if state == BLOCKED:
        return None
    return default


def resolve(mode: ConfigurationMode, readings: Iterable[TierReading]) -> Configuration:
    readings = tuple(readings)
    values: dict[str, object] = {}
    unknown: set[str] = set()
    for key in mode.keys:
        state, value = _lookup(readings, key.name)
        if state == FOUND:
            values[key.name] = value
        else:
            values[key.name] = key.default
        if state == BLOCKED:
            unknown.add(key.name)
    return Configuration(values=values, unknown=frozenset(unknown))
