"""The registry of the field kinds a workflow may name: the lookup by name, and the eleven core kinds."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.mode.field_kind import FieldKind


@dataclass(frozen=True)
class KindRegistry:
    kinds: tuple[FieldKind, ...]

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(kind.value for kind in self.kinds)

    def lookup(self, name: str) -> FieldKind | None:
        return next((kind for kind in self.kinds if kind.value == name), None)


CORE_KINDS = KindRegistry(tuple(FieldKind))
