"""The plan of rekeying one ADR of a lane: its location and the key that is rewritten."""

from dataclasses import dataclass

from nwcore.domain.lane.location import LaneLocation


@dataclass(frozen=True)
class RekeyPlan:
    location: LaneLocation
    key: str
