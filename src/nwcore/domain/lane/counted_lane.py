from dataclasses import dataclass

from nwcore.domain.lane.counted_kind import CountedKind
from nwcore.domain.lane.holds import Holds


@dataclass(frozen=True)
class CountedLane:
    kind: CountedKind
    name: str
    holds: Holds
