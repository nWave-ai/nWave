"""One lane temporary folder as the listing reports it: its path, its state, its size and its age in whole days (both None when
the folder could not be read in full, so no partial total is ever reported), the count of unreadable working directories that
could hold it, the count of foreign unreadable working directories that the folder's permissions rule out, and the reason its
state is what it is. The reason is empty for STALE."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.lane.folder_state import FolderState


@dataclass(frozen=True)
class LaneFolderEntry:
    folder: Path
    state: FolderState
    size_bytes: int | None
    age_days: int | None
    unchecked: int
    ruled_out: int
    reason: str
