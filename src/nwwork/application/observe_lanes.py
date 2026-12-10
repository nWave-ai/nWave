"""Which registered worktree opens each feature's lane, read from the parsed git listing.

A lane is open exactly when a registered worktree is on the branch lane/<feature> and is not
prunable. A listing that could not be read leaves every feature unobserved: nothing is guessed.
"""

from nwcore.result.outcome import Built, Refused
from nwwork.domain.feature_id import FeatureId
from nwwork.domain.lane_location import lane_ref
from nwwork.domain.lane_observation import LaneObservation, Observed, Unobserved
from nwwork.domain.work_item import WorkItem
from nwwork.domain.worktree import Worktree


def _observe(
    feature: FeatureId, listing: Built[tuple[Worktree, ...]] | Refused
) -> LaneObservation:
    if isinstance(listing, Refused):
        return Unobserved(reason="; ".join(defect.what for defect in listing.defects))
    ref = lane_ref(feature)
    for worktree in listing.value:
        if worktree.branch == ref and not worktree.prunable:
            return Observed(worktree)
    return Observed(None)


def observe_lanes(
    items: tuple[WorkItem, ...], listing: Built[tuple[Worktree, ...]] | Refused
) -> dict[FeatureId, LaneObservation]:
    return {item.id: _observe(item.id, listing) for item in items}
