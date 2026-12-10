"""One masked observation with the names of the masks that produced it, so two sides can be checked to mask alike."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.equivalence.observation import Observation


@dataclass(frozen=True)
class Observed:
    masks: tuple[str, ...]
    observation: Observation
