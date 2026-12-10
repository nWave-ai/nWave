"""Where a lane's worktree is made: inside the checkout, or in a destination folder with a temporary folder under the cache folder."""

from __future__ import annotations

from enum import Enum


class LaneLayout(Enum):
    IN_TREE = "in-tree"
    DESTINATION = "destination"
