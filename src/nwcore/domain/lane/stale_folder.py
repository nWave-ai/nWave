"""The decision of one lane temporary folder: LIVE, IN_USE, STALE, STALE_UNPROVEN or UNDECIDED.

A folder is STALE only when the registered worktree names are known, none has the folder's name, no readable working
directory lies inside it, and no unreadable working directory could hold it. When one could, the folder is STALE_UNPROVEN.
Pure: the adapters pass their results in; a result that is not known is None.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.arguments.checks import (
    exact,
    exact_texts,
    optional_exact,
    refused_by_value,
)
from nwcore.domain.arguments.path_check import exact_path


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.lane.folder_state import FolderState


def _is_held(folder: Path, holders: tuple[Path, ...]) -> bool:
    return any(holder.is_relative_to(folder) for holder in holders)


@refused_by_value
def held_by(folder: Path, holders: tuple[Path, ...]) -> bool:
    """True when a working directory is the folder or lies inside it. Both paths must be resolved by the caller."""
    root = exact_path(folder, "held_by", "folder")
    entries = exact(holders, tuple, "held_by", "holders")
    paths = tuple(exact_path(item, "held_by", "holders") for item in entries)
    return _is_held(root, paths)


@refused_by_value
def judge_lane_folder(
    folder: Path,
    registered: frozenset[str] | None,
    holders: tuple[Path, ...] | None,
    unreadable_may_hold: bool = False,
) -> FolderState:
    """The state of folder given the names of its project's registered worktrees (None when they are not known), the readable
    working directories of the processes (None when the table is not known at all), and whether an unreadable working
    directory could hold the folder."""
    from nwcore.domain.lane.folder_state import FolderState

    root = exact_path(folder, "judge_lane_folder", "folder")
    names = optional_exact(registered, frozenset, "judge_lane_folder", "registered")
    known_names = (
        None
        if names is None
        else frozenset(exact_texts(names, frozenset, "judge_lane_folder", "registered"))
    )
    known_holders = optional_exact(holders, tuple, "judge_lane_folder", "holders")
    paths = (
        None
        if known_holders is None
        else tuple(
            exact_path(item, "judge_lane_folder", "holders") for item in known_holders
        )
    )
    may_hold = exact(
        unreadable_may_hold, bool, "judge_lane_folder", "unreadable_may_hold"
    )
    if known_names is not None and root.name in known_names:
        return FolderState.LIVE
    if paths is not None and _is_held(root, paths):
        return FolderState.IN_USE
    if known_names is None or paths is None:
        return FolderState.UNDECIDED
    if may_hold:
        return FolderState.STALE_UNPROVEN
    return FolderState.STALE
