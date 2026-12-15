"""The planning record of one feature: what it is, its epic, its order and its commitment to the release.

The record never holds a state, a worktree path, a commit or a release number: those are derived
from git at every read. ready_at is the UTC time of the commitment, or None when the feature is not
committed to the current release.
"""

from dataclasses import dataclass

from nwwork.domain.epic_id import EpicId
from nwwork.domain.feature_id import FeatureId


@dataclass(frozen=True)
class WorkItem:
    id: FeatureId
    title: str
    text: str
    epic: EpicId | None
    size: str | None
    rank: int
    aliases: tuple[str, ...]
    ready_at: str | None
