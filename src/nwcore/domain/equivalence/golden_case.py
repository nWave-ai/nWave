"""A recorded case: the case that was run, the names of the masks applied, and the masked observation it produced."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.equivalence.case import Case
    from nwcore.domain.equivalence.observation import Observation


@dataclass(frozen=True)
class GoldenCase:
    case: Case
    masks: tuple[str, ...]
    observation: Observation
