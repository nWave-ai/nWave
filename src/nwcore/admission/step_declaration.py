"""The fields a step declares, as values the caller passes to admission: names are unique, and nothing is read here."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.admission.field_declaration import FieldDeclaration


@dataclass(frozen=True)
class StepDeclaration:
    fields: tuple[FieldDeclaration, ...]

    def __post_init__(self) -> None:
        names = [declared.name for declared in self.fields]
        if len(set(names)) != len(names):
            raise ValueError(f"a step declares each field once, got {sorted(names)}")

    def field(self, name: str) -> FieldDeclaration | None:
        return next(
            (declared for declared in self.fields if declared.name == name), None
        )
