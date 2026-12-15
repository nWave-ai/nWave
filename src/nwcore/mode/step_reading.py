"""The raw values one step table holds, with its fields already declared, before the step's declaration is checked.

A boundary record, not a domain value: the step rules decide whether these values make a step.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.field_spec import FieldSpec


@dataclass(frozen=True)
class StepReading:
    id: str
    title: str
    help: str
    needs: tuple[str, ...]
    repeat: bool
    replay: bool
    verdict: bool
    prereview: bool
    fields: tuple[FieldSpec, ...]
    skills: tuple[str, ...]
    sizes: tuple[Size, ...] | None
    pauses: tuple[Size, ...]
    sizes_key: str | None = None
