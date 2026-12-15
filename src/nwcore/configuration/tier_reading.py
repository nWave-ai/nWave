"""What one tier holds: the declared values present and valid, the defects found, and whether the tier is unusable.

unknown is true only when the tier cannot be used at all (unreadable, not JSON, not one object); a tier with some
invalid values still holds its valid values, and the defects say which ones are not usable.

declared is the set of key names the reading's view declares (ADR-CORE-003 D1.7), or None when no view is known. A read of
a key outside the declared set raises UndeclaredKeyRead (see declared_values).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.configuration.declared_values import DeclaredValues


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.result.defect import Defect


@dataclass(frozen=True)
class TierReading:
    tier: str
    source: str
    values: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))
    defects: tuple[Defect, ...] = ()
    unknown: bool = False
    declared: frozenset[str] | None = None
    refused: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", DeclaredValues(self.values, self.declared))
