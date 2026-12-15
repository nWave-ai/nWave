"""The configuration a mode reads: every declared key with its value or its default, and the keys whose value is unknown.

A key is unknown when a tier that could set it is unusable; its value is then None, which callers must not read as
a default.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class Configuration:
    values: Mapping[str, object]
    unknown: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))

    def value(self, name: str) -> object:
        return self.values[name]
