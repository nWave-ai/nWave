"""The first observable that two sides disagree on: the field it belongs to and the WHAT/WHY/HOW that explains it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.equivalence.finding import Finding


@dataclass(frozen=True)
class Difference:
    field: str
    finding: Finding
