"""The git facts and the git effects of removing one lane, shared by every lane verb that removes a lane.

The facts are what the pure decision (nwcore.domain.lane.blockers.blockers_of) judges. The effects delete the worktree
without force and the branch at the tip that was judged, so git refuses any change made after the judgement. The uv
environment of the lane is removed with it, because it lives outside the worktree (nwcore.domain.lane.placement).
"""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

from nwcore.adapters.lane import worktree_git
from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.branch import DeliveryBranch
from nwcore.domain.lane.placement import lane_environment_folder
from nwcore.domain.lane.reclaim_facts import ReclaimFacts


if TYPE_CHECKING:
    from pathlib import Path


@refused_by_value
def read_facts(top: Path, integrated_into: str, branch: str) -> ReclaimFacts:
    """The facts of the lane worktree top on branch, judged against the ref integrated_into (the trunk, or a candidate
    commit that will become the trunk). Every fact is read by git; none is inferred."""
    root = exact_path(top, "read_facts", "top")
    target = exact_text(integrated_into, "read_facts", "integrated_into")
    name = exact_text(branch, "read_facts", "branch")
    return ReclaimFacts(
        dirty=worktree_git.dirty_paths(root),
        ignored=worktree_git.ignored_paths(root),
        unintegrated=worktree_git.unintegrated_commits(root, target, name),
        merges=worktree_git.merge_commits(root, target, name),
        checked_out_in=worktree_git.checked_out_elsewhere(root, name),
        untracked=worktree_git.untracked_paths(root),
    )


def remove_lane(main: Path, top: Path, branch: DeliveryBranch, tip: str) -> None:
    """Removes the lane worktree at top, then its branch at tip, then its uv environment. Each git step is git's own; a
    refusal raises GitHooksError. The environment is removed last: nothing of the lane is left when it is gone."""
    checkout = exact_path(main, "remove_lane", "main")
    folder = exact_path(top, "remove_lane", "top")
    delivery = exact(branch, DeliveryBranch, "remove_lane", "branch")
    commit = exact_text(tip, "remove_lane", "tip")
    worktree_git.remove_worktree(checkout, folder)
    worktree_git.delete_branch(checkout, delivery, commit)
    remove_lane_environment(checkout, folder.name)


def remove_lane_environment(main: Path, lane: str) -> None:
    """Removes the uv environment folder of the lane named lane, if it exists. Raises OSError when the removal fails."""
    checkout = exact_path(main, "remove_lane_environment", "main")
    name = exact_text(lane, "remove_lane_environment", "lane")
    folder = lane_environment_folder(worktree_git.common_directory(checkout), name)
    if folder.exists():
        shutil.rmtree(folder)
