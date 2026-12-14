"""The plan of an open whose reads found nothing to refuse: the branch, the worktree folder, the base commit, the temporary
folder of the layout when it has one, the notes the reads produced, and the commit-hook files as they were before the open,
so a later refusal removes only what the open wrote."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.lane.open.lane_note import LaneNote


@dataclass(frozen=True)
class LanePlan:
    branch: str
    folder: Path
    base_commit: str
    lane_folder: Path | None
    notes: tuple[LaneNote, ...]
    hooks_before: tuple[bytes | None, ...] | None
    authorized_by: str | None = None
