"""The temporary folder a delivery lane owns: the TMPDIR of every test run of the lane, under its project folder."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.storage.lane_layout import LANE_FOLDERS_PARTS, lane_segment


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.storage.project_folder import ProjectFolder


@dataclass(frozen=True)
class LaneTemporaryFolder:
    path: Path

    @classmethod
    def for_lane(
        cls, cache: Path, project: ProjectFolder, lane: str
    ) -> LaneTemporaryFolder:
        """The folder of the lane named lane, under its project folder, under the lane folders of the cache folder given."""
        return cls(
            cache.joinpath(*LANE_FOLDERS_PARTS, project.name, lane_segment(lane))
        )
