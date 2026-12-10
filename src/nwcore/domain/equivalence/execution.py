"""One run as the port returns it: the raw observation and the temporary root it ran in, which a mask needs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.equivalence.observation import Observation


@dataclass(frozen=True)
class Execution:
    root: str
    observation: Observation
