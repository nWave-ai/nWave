"""The layout of the delivery lane temporary folders: the branch prefix of a lane, the two roots and the name rules.

The folders are rows of the common location table (ADR-CORE-003 A2 row 7, P10): the lane folders and the legacy folders are
children of the cache row, so each path is cache.directory joined with the segments the table names. The two roots are
siblings, so no path under the legacy root is ever a lane folder, whatever name a legacy folder has: the namespaces are
disjoint by construction. The branch of a lane is LANE_BRANCH_PREFIX followed by the lane's name, the same name nwdes lane
open gives it (ADR-CORE-003 Amendment 1, F1); lane open creates it and the test queue recognises the lane by it.
"""

from nwcore.domain.location.common_locations import COMMON_LOCATIONS


LANE_BRANCH_PREFIX = "lane/"
LANE_FOLDERS_PARTS = COMMON_LOCATIONS.segments("cache.lane_folders")
LEGACY_PARTS = COMMON_LOCATIONS.segments("cache.legacy")
DIGEST_LENGTH = 12
UNNAMED_REPOSITORY = "project"


def lane_segment(lane: str) -> str:
    """The lane name as one path segment; a name that is not one segment is a programming error."""
    if lane in ("", ".", "..") or "/" in lane:
        raise ValueError(f"the lane name {lane!r} is not one path segment")
    return lane
