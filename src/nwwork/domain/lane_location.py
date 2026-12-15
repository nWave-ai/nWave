"""Where a feature's lane lies: its branch, its root and its folder, all built from the configured layout.

The branch name lane/<feature> is the lane convention of this release, not a setting. The folder is
the layout template with the feature and its epic substituted.
"""

from dataclasses import dataclass

from nwcore.domain.storage.lane_layout import LANE_BRANCH_PREFIX
from nwcore.result.outcome import Built, Refused
from nwwork.domain.configuration import Configuration
from nwwork.domain.epic_id import EpicId
from nwwork.domain.feature_id import FeatureId
from nwwork.domain.layout import layout_template
from nwwork.domain.work_item import WorkItem


LANE_REF_PREFIX = "refs/heads/" + LANE_BRANCH_PREFIX


@dataclass(frozen=True)
class LaneLocation:
    feature: FeatureId
    epic: EpicId
    branch: str
    root: str
    path: str


def lane_branch(feature: FeatureId) -> str:
    return LANE_BRANCH_PREFIX + feature.text


def lane_ref(feature: FeatureId) -> str:
    return LANE_REF_PREFIX + feature.text


def lane_location(
    config: Configuration, item: WorkItem
) -> Built[LaneLocation] | Refused:
    """The location of the lane of an item that has an epic; a caller checks the epic first."""
    if item.epic is None:
        raise ValueError(f"the lane of {item.id.text} has no location without an epic")
    layout = layout_template(config.layout)
    if isinstance(layout, Refused):
        return layout
    return Built(
        LaneLocation(
            feature=item.id,
            epic=item.epic,
            branch=lane_branch(item.id),
            root=layout.value.root,
            path=layout.value.lane_path(item.epic, item.id),
        )
    )
