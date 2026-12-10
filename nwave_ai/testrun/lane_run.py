"""The temporary folder of a test run started in a delivery lane.

A lane is a linked git worktree whose branch is the delivery branch of its folder name (LANE_BRANCH_PREFIX followed by the
name). A run started in a lane with no TMPDIR of its own gets the lane's temporary folder as its TMPDIR, creates the folder
when it is missing, and names the folder on its notice line, so the executor sees where its test files go. The folder lies
under the project of the lane, so it is found from the lane alone. A run that names a TMPDIR keeps it, and so does a root
that is not a lane; the notice is printed only when the lane folder is given. A folder an earlier release made for the
lane is never used: it is returned as a warning of the run, which the queue prints once.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from nwave_ai.testrun.refusal import Refusal
from nwcore.adapters.configuration.cache_folder_of import cache_folder_of
from nwcore.domain.storage.lane_layout import LANE_BRANCH_PREFIX
from nwcore.domain.storage.lane_temporary_folder import LaneTemporaryFolder
from nwcore.domain.storage.legacy_lane_folder import LegacyLaneFolder
from nwcore.domain.storage.project_folder import ProjectFolder
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from collections.abc import Mapping


GIT_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class LaneRun:
    """The environment a run in a lane is given, the notice that names its temporary folder (None outside a lane), and
    the warnings the run must print (the report of a legacy folder of the lane, empty when there is none)."""

    environment: Mapping[str, str]
    notice: str | None
    warnings: tuple[str, ...] = ()


def lane_run(
    root: Path, home: Path, environment: Mapping[str, str]
) -> LaneRun | Refusal:
    """The environment of a run in root: the lane's folder as TMPDIR when root is a lane and the run has none, else as given."""
    if environment.get("TMPDIR"):
        return LaneRun(environment=environment, notice=None)
    common = _lane_common_directory(root, environment)
    if common is None:
        return LaneRun(environment=environment, notice=None)
    project = ProjectFolder.of(common.resolve())
    resolved = cache_folder_of(root, home)
    if isinstance(resolved, Refused):
        first = resolved.defects[0]
        return Refusal(what=first.what, why=first.why, how=first.how)
    cache = resolved.value
    folder = LaneTemporaryFolder.for_lane(cache, project, root.name).path
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return Refusal(
            what=f"the lane temporary folder {folder} cannot be created: {error.strerror or error}",
            why="the test run writes its temporary files into that folder, so the run cannot start without it",
            how=f"make the parent of {folder} writable, or point HOME at a folder the account may write, then run the tests again",
        )
    warnings = tuple(
        line
        for legacy in LegacyLaneFolder.candidates(cache, root.name, project)
        if legacy.path.is_dir()
        for line in legacy.report()
    )
    return LaneRun(
        environment={**environment, "TMPDIR": str(folder)},
        notice=f"lane temporary folder {folder} is the TMPDIR of this run",
        warnings=warnings,
    )


def _lane_common_directory(root: Path, environment: Mapping[str, str]) -> Path | None:
    """The git common directory of root when root is a linked worktree on the delivery branch of its own folder name."""
    branch = _git(root, environment, "symbolic-ref", "--quiet", "--short", "HEAD")
    if branch != f"{LANE_BRANCH_PREFIX}{root.name}":
        return None
    git_dir = _git(
        root, environment, "rev-parse", "--path-format=absolute", "--git-dir"
    )
    common = _git(
        root, environment, "rev-parse", "--path-format=absolute", "--git-common-dir"
    )
    if git_dir is None or common is None or git_dir == common:
        return None
    return Path(common)


def in_delivery_lane(root: Path, environment: Mapping[str, str]) -> bool:
    """True when root is a delivery lane: a run with no TMPDIR there takes the lane temporary folder."""
    return _lane_common_directory(root, environment) is not None


def lane_cache_refusal(
    root: Path, home: Path, environment: Mapping[str, str]
) -> Refusal | None:
    """The refusal of a delivery lane whose repository names the cache folder, checked before any placement or lane folder;
    None for a run that is not in a lane or whose cache folder is allowed."""
    if _lane_common_directory(root, environment) is None:
        return None
    resolved = cache_folder_of(root, home)
    if isinstance(resolved, Refused):
        first = resolved.defects[0]
        return Refusal(what=first.what, why=first.why, how=first.how)
    return None


def _git(root: Path, environment: Mapping[str, str], *arguments: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *arguments],
            env=dict(environment),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None
