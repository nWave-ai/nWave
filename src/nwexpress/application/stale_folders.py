"""Lists the lane temporary folders that belong to no live lane, for `nwexpress lane folders`. The listing is read-only.

Each folder is judged by the pure rule in nwcore (judge_lane_folder), on facts read here: the worktree names git registers in
the checkout, the working directories of the processes read through the process table port, and the folder's size and age.
A working directory that cannot be read is counted: it makes a folder STALE_UNPROVEN when it could hold the folder, and the
listing says how many. A folder whose size or age cannot be read in full is UNDECIDED, with the reason, and no size is given:
a partial total is never reported. A folder whose location or path cannot be read is UNDECIDED too, because the holders of a
folder are matched by its location. A read that fails for the whole listing (the lane folders root, the process table, the
worktrees of the checkout) stops the listing with a refusal rather than leaving a folder out in silence. Nothing here deletes a
folder; the root removes a listed folder by its full path after the owner's go.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, TypeVar

from nwcore.adapters.lane import worktree_git
from nwcore.adapters.lane.folder_reach import path_entries
from nwcore.adapters.lane.lane_folder_facts import folder_facts
from nwcore.adapters.lane.lane_folder_scan import scan_lane_folders
from nwcore.adapters.lane.resolved_location import resolve_location
from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.lane.folder_state import FolderState
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.lane.lane_folder_entry import LaneFolderEntry
from nwcore.domain.lane.live_lanes import live_lane_names
from nwcore.domain.lane.path_reach import could_reach
from nwcore.domain.lane.process_table_read import ProcessTableRead
from nwcore.domain.lane.process_user import ProcessUser
from nwcore.domain.lane.stale_folder import judge_lane_folder
from nwcore.domain.storage.project_folder import ProjectFolder
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path


DAY_SECONDS = 86400
MISSED_SHOWN = 3
T = TypeVar("T")
ReadTable = Callable[[], ProcessTableRead]


def list_stale_folders(
    repo: Path, cache: Path, read_table: ReadTable, now: float
) -> tuple[LaneFolderEntry, ...]:
    """Every lane temporary folder under the cache folder that belongs to no live lane, in the order of the scan. A folder
    of a live lane is left out; the others are reported with their state."""
    project = _project_of(repo)
    entries = (_decide(site, repo, project, read_table, now) for site in _sites(cache))
    return tuple(
        entry
        for entry in entries
        if entry is not None and entry.state is not FolderState.LIVE
    )


def _sites(cache: Path) -> tuple[tuple[str | None, Path], ...]:
    try:
        return _admitted(scan_lane_folders(cache))
    except OSError as error:
        raise _unreadable(f"the lane temporary folders under {cache}", error) from None


def _project_of(repo: Path) -> ProjectFolder:
    try:
        return ProjectFolder.of(worktree_git.common_directory(repo))
    except (GitHooksError, OSError) as error:
        raise Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=f"{repo} cannot be read as a git checkout, so the lane temporary folders of its project cannot be decided: {error}",
            why="the listing decides on the worktrees git registers in the checkout, and a folder that is not a checkout registers none",
            how="run the command with --repo-root set to a git checkout, the main checkout of the repository, for example nwexpress lane folders --repo-root <checkout>",
        ) from None


def _registered(repo: Path) -> frozenset[str]:
    try:
        return frozenset(
            _admitted(live_lane_names(worktree_git.worktree_listing(repo)))
        )
    except (OSError, GitHooksError) as error:
        raise _unreadable(f"the worktrees of {repo}", error) from None


def _table(read_table: ReadTable) -> ProcessTableRead:
    try:
        return _admitted(read_table())
    except OSError as error:
        raise _unreadable("the process table", error) from None


def _decide(
    site: tuple[str | None, Path],
    repo: Path,
    project: ProjectFolder,
    read_table: ReadTable,
    now: float,
) -> LaneFolderEntry | None:
    """The state and the facts of one folder, read now. A folder of another project, or of an earlier release, has no worktree
    names known from this checkout. Unreadable working directories count when they could reach the folder: those of this user
    and of root always could; those of other users only when no entry of the folder's path denies them. A folder whose size, age,
    path or location cannot be read in full is never STALE: it is UNDECIDED, with the reason. A folder gone before it is read
    gives None: it is not listed."""
    project_name, folder = site
    owned = project_name == project.name
    registered = _registered(repo) if owned else None
    table = _table(read_table)
    problems: list[str] = []
    try:
        resolved = _admitted(resolve_location(folder, strict=True))
    except FileNotFoundError:
        return None  # gone before it is read: nothing of it is left to list
    except OSError as error:
        problems.append(
            f"its location could not be resolved ({error.strerror or error}), so its holders cannot be matched"
        )
        resolved = folder
    try:
        entries = _admitted(path_entries(resolved))
    except OSError as error:
        problems.append(
            f"its path could not be read ({error.strerror or error}), so every foreign process counts as able to hold it"
        )
        entries = ()
    could_hold = sum(
        1 for uid in table.foreign if could_reach(entries, ProcessUser(uid))
    )
    unchecked = table.unknown + could_hold
    ruled_out = len(table.foreign) - could_hold
    state = _admitted(
        judge_lane_folder(resolved, registered, table.holders, unchecked > 0)
    )
    facts = _admitted(folder_facts(folder))
    if (facts.missed or problems) and state in (
        FolderState.STALE,
        FolderState.STALE_UNPROVEN,
    ):
        state = FolderState.UNDECIDED
    age = (
        None
        if facts.newest is None
        else max(0, int((now - facts.newest) // DAY_SECONDS))
    )
    return LaneFolderEntry(
        folder=folder,
        state=state,
        size_bytes=facts.size_bytes,
        age_days=age,
        unchecked=unchecked,
        ruled_out=ruled_out,
        reason=_reason(state, owned, unchecked, facts.missed, "; ".join(problems)),
    )


def _unreadable(what: str, error: BaseException) -> Refusal:
    return Refusal(
        refusal_id=RefusalId.INPUT_UNREADABLE,
        what=f"{what} could not be read: {error}",
        why="the listing cannot tell whether a folder under it is stale, so it stops rather than leave that folder out in silence",
        how="give this user read access to what is named above, then run nwexpress lane folders --repo-root <checkout> again",
    )


def _admitted(value: T | ArgumentRefused) -> T:
    """The value of a decision whose arguments this module built itself: a refusal here is a programming error."""
    if isinstance(value, ArgumentRefused):
        raise AssertionError(f"the lane decision refused its own argument: {value}")
    return value


def _reason(
    state: FolderState,
    owned: bool,
    unchecked: int,
    unread: tuple[str, ...],
    problem: str,
) -> str:
    parts: list[str] = []
    if unread:
        more = len(unread) - MISSED_SHOWN
        tail = f"; and {more} more" if more > 0 else ""
        parts.append(
            "its size and age could not be read in full, so none is given: "
            + "; ".join(unread[:MISSED_SHOWN])
            + tail
        )
    if problem:
        parts.append(problem)
    own = _state_reason(state, owned, unchecked)
    if own:
        parts.append(own)
    return "; ".join(parts)


def _state_reason(state: FolderState, owned: bool, unchecked: int) -> str:
    if state is FolderState.IN_USE:
        return "a readable process has it as its working directory"
    if state is FolderState.UNDECIDED and not owned:
        return "its project is not the project of this checkout, so its worktrees are not known here; run the listing from its own checkout"
    if state is FolderState.STALE_UNPROVEN:
        return (
            f"{unchecked} process working directories could not be read and could not be checked; "
            "those processes may hold this folder"
        )
    return ""
