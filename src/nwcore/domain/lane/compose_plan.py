"""The plan of composing a lane: its location, the trunk it merges with and the trunk tip it expects."""

from dataclasses import dataclass

from nwcore.domain.lane.location import LaneLocation


@dataclass(frozen=True)
class ComposePlan:
    location: LaneLocation
    trunk: str
    expected: str
