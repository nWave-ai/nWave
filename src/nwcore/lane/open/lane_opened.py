"""A lane the open made: its worktree folder, its branch, its base commit, its temporary folder when the layout has one, the
commit-hook report when the flavour installs hooks, and the notes its reads produced."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.lane.open.hook_report import HookReport
    from nwcore.lane.open.lane_note import LaneNote


@dataclass(frozen=True)
class LaneOpened:
    folder: Path
    branch: str
    commit: str
    lane_folder: Path | None
    hooks: HookReport | None
    notes: tuple[LaneNote, ...]
    authorized_by: str | None = None
