"""The decided start of one lane: where it goes and the trunk tip it begins from."""

from dataclasses import dataclass

from nwwork.domain.lane_location import LaneLocation


@dataclass(frozen=True)
class StartPlan:
    location: LaneLocation
    trunk_tip: str
    authorized_by: str | None = None
