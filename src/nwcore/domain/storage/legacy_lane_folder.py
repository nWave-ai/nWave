"""A folder under the legacy root where no lane keeps its folder now: named after a lane, or after a project.

A legacy folder is never used as a lane's TMPDIR and never removed by the tool; it is reported.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.storage.lane_layout import LEGACY_PARTS, lane_segment


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.storage.project_folder import ProjectFolder


@dataclass(frozen=True)
class LegacyLaneFolder:
    """A folder under the legacy root where no lane keeps its folder now: named after a lane, or after a project."""

    path: Path

    @classmethod
    def candidates(
        cls, cache: Path, lane: str, project: ProjectFolder
    ) -> tuple[LegacyLaneFolder, ...]:
        """The legacy folders a command meets for this lane: the folder named after the lane, and the one named after
        the project, which a legacy folder can carry by name alone. When the lane has the project folder name, both names
        are one directory, so each path is kept once, in first-occurrence order: every command reports one entry per directory."""
        legacy_root = cache.joinpath(*LEGACY_PARTS)
        names = dict.fromkeys((lane_segment(lane), project.name))
        return tuple(cls(legacy_root.joinpath(name)) for name in names)

    def report(self) -> tuple[str, str, str]:
        """The WHAT, WHY and HOW lines that name this folder and the command a person runs to remove it."""
        return (
            f"WHAT: legacy lane temporary folder {self.path} exists under the legacy root, where no lane keeps its folder now",
            "WHY: a lane keeps its temporary folder under its project in the lane folders root; this folder is neither used as a TMPDIR nor removed by the tool",
            f"HOW: remove it with: rm -r {self.path}",
        )
