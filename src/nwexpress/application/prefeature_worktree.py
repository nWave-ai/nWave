"""Makes the pre-feature copy of a probe as a git linked worktree at the base commit, and removes it when the probe ends.

The copy is made the way the lane open verb makes a delivery worktree: the storage guard admits its folder before anything
is written, then git worktree add creates it, detached at the base commit so that it names no branch. The delivery-root
admission accepts it as a linked worktree, which is why a case that runs an nwexpress verb in the copy is not refused by
the admission's root clause.

Commit hooks and the trunk guard are not installed: they would change the hook directory the copy shares with the
candidate. The copy is removed on every exit, success or failure, by its own path with git worktree remove --force, since a
case run leaves untracked files in its folder. No other worktree is pruned or touched.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.lane import worktree_git
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwexpress.application.storage_guard import admit_directory, read_policy
from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from collections.abc import Iterator

    from nwexpress.domain.baseline import Baseline


@contextmanager
def prefeature_worktree(baseline: Baseline, target: Path) -> Iterator[Path]:
    """The base commit as a linked worktree at target, valid inside the with-block; target is removed when the block ends."""
    if baseline.top is None or baseline.sha is None:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the pre-feature tree cannot be read: {baseline.reason}",
            why="a probe needs the code as it was before the change, and no base commit is on record",
            how="initialize the workspace again from a revision that names a commit of the repository",
        )
    main = Path(baseline.top)
    _remove_copy(main, target)
    admit_directory(
        target,
        policy=read_policy(main, Path.home()),
        command="probe",
        configuration=main.joinpath(*LOCATIONS.segments("configuration.file")),
        lane=True,
    )
    try:
        worktree_git.add_detached_worktree(main, target, baseline.sha)
    except GitHooksError as error:
        raise Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"git could not add the pre-feature worktree {target} at {baseline.sha}: {error}",
            why="a probe judges each case on the code before the change, and that copy must be a git worktree at the base commit",
            how=f"check that git -C {main} worktree list holds no stale entry for {target}, and that git -C {main} cat-file -e {baseline.sha} succeeds, then run the probe again",
        ) from None
    try:
        yield target
    finally:
        _remove_copy(main, target)


def _remove_copy(main: Path, target: Path) -> None:
    """Removes the copy this command created, by its own path: its folder and its registration. No other worktree is pruned."""
    try:
        if target.exists():
            worktree_git.remove_own_worktree(main, target)
    except (OSError, GitHooksError) as error:
        raise Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the pre-feature worktree {target} could not be removed: {error}",
            why="a registered worktree left behind stays in the repository's worktree list and holds its folder",
            how=f"remove the worktree at {target} with git -C {main} worktree remove --force {target}, then run the probe again",
        ) from None
