"""The location of a lane: its folder under the configured lanes root and the branch it holds. Pure value and naming rule."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.arguments.checks import exact_text, refused_by_value
from nwcore.domain.storage.lane_layout import LANE_BRANCH_PREFIX


@dataclass(frozen=True)
class LaneLocation:
    root: str
    feature: str
    path: str
    branch: str


@refused_by_value
def default_branch(feature: str) -> str:
    """The branch a lane of this feature holds when the configuration names none."""
    return LANE_BRANCH_PREFIX + exact_text(feature, "default_branch", "feature")
