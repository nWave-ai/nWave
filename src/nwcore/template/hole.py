"""One declared placeholder of a template: its name and the class its value comes from."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.template.hole_class import HoleClass


@dataclass(frozen=True)
class Hole:
    name: str
    hole_class: HoleClass
