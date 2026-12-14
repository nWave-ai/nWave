"""Read the facts a start decides on: the ignore status of the layout root, the freedom of the lane
folder and branch, and the trunk tip. Only read; the decision is taken by the pure core.

A fact is read only when the feature and its epic are recorded and its id is valid; otherwise it is
None and the decision does not run that check.
"""

from pathlib import Path

from nwcore.adapters.lane import worktree_git
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.result.outcome import Built, Refused
from nwwork.domain.configuration import Configuration
from nwwork.domain.feature_id import feature_id
from nwwork.domain.lane_location import LaneLocation, lane_location, lane_ref
from nwwork.domain.start_facts import StartFacts
from nwwork.domain.work_item import WorkItem
from nwwork.shell import git


def _location(
    config: Configuration, items: tuple[WorkItem, ...], feature_text: str
) -> LaneLocation | None:
    identifier = feature_id(feature_text)
    if isinstance(identifier, Refused):
        return None
    for item in items:
        if item.id == identifier.value and item.epic is not None:
            located = lane_location(config, item)
            return located.value if isinstance(located, Built) else None
    return None


def _counted_listings(root: Path, trunk: str):
    """The worktree and branch facts the open limit counts lanes from, or None when git could not list them (the start then
    refuses, naming the listing it could not read)."""
    try:
        return worktree_git.counted_lane_facts(root, trunk)
    except GitHooksError:
        return None


def read_start_facts(
    root: Path, config: Configuration, items: tuple[WorkItem, ...], feature_text: str
) -> Built[StartFacts] | Refused:
    tip = git.commit_of(root, f"refs/heads/{config.trunk}")
    if isinstance(tip, Refused):
        return tip
    location = _location(config, items, feature_text)
    root_ignored = None
    lane_path_free = None
    if location is not None:
        root_ignored = False
        if location.root:
            ignored = git.ignored(root, location.root + "/")
            if isinstance(ignored, Refused):
                return ignored
            root_ignored = ignored.value
        lane_path_free = not (root / location.path).exists()
    branch_free = None
    identifier = feature_id(feature_text)
    if not isinstance(identifier, Refused):
        exists = git.ref_exists(root, lane_ref(identifier.value))
        if isinstance(exists, Refused):
            return exists
        branch_free = not exists.value
    return Built(
        StartFacts(
            root_ignored=root_ignored,
            lane_path_free=lane_path_free,
            branch_free=branch_free,
            trunk_tip=tip.value,
            counted=_counted_listings(root, config.trunk),
        )
    )
