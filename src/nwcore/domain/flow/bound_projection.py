"""A projection bound to its record schemas and its named cores: its label, its printed form and its sections in order."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.flow.bound_section import BoundSection


@dataclass(frozen=True)
class BoundProjection:
    id: str
    label: str
    form: str
    sections: tuple[BoundSection, ...]
