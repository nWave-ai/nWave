"""The plan of opening a lane: where it is placed, the trunk it begins from and whether its worktree is present."""

from dataclasses import dataclass

from nwcore.domain.lane.location import LaneLocation


@dataclass(frozen=True)
class OpenPlan:
    location: LaneLocation
    trunk: str
    present: bool
    authorized_by: str | None = None
