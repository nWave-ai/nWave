"""The git calls a delivery worktree needs: resolving a commit, adding and removing the worktree, deleting its branch at
the tip that was proven, and the facts reclaim reads (uncommitted and ignored paths, commits not integrated into the
trunk by patch equivalence, merge commits).

Every call raises GitHooksError with git's own message when git refuses; nothing is returned as an empty fact.
Deleting a branch is an update-ref with the expected old value: git refuses the deletion when the branch moved after
the proof, so no blind force is used anywhere in this module.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.lane.git_call import call_git
from nwcore.adapters.lane.lane_listing import branch_names, read_worktree_facts
from nwcore.adapters.lane.resolved_location import resolve_location
from nwcore.domain.arguments.checks import (
    exact,
    exact_text,
    refused_by_value,
)
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.branch import DeliveryBranch
from nwcore.domain.lane.branch_fact import BranchFact
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.lane.git_output import (
    commit_words,
    holder_paths,
    nul_paths,
    status_paths,
    unintegrated_shas,
)
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from nwcore.domain.lane.git_completed import GitCompleted


@refused_by_value
def resolve_commit(repository: Path, name: str) -> str | None:
    """The commit a revision names in the repository, or None when it names no commit."""
    root = exact_path(repository, "resolve_commit", "repository")
    revision = exact_text(name, "resolve_commit", "name")
    completed = _git(
        root,
        "rev-parse",
        "--verify",
        "--quiet",
        f"{revision}^{{commit}}",
        expected=(0, 1),
    )
    if completed.returncode != 0:
        return None
    return completed.stdout.decode("utf-8").strip()


@refused_by_value
def common_directory(top: Path) -> Path:
    """The repository's common git directory, shared by the primary checkout and every linked worktree."""
    root = exact_path(top, "common_directory", "top")
    completed = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    location = Path(completed.stdout.decode("utf-8").strip())
    try:
        return resolve_location(location)
    except OSError as error:
        raise GitHooksError(
            f"the common git directory {location} cannot be resolved: {error.strerror or error}"
        ) from error


@refused_by_value
def current_branch(top: Path) -> str | None:
    """The branch the worktree has checked out, or None when its HEAD is detached."""
    root = exact_path(top, "current_branch", "top")
    completed = _git(
        root, "symbolic-ref", "--quiet", "--short", "HEAD", expected=(0, 1)
    )
    if completed.returncode != 0:
        return None
    return completed.stdout.decode("utf-8").strip()


def add_worktree(main: Path, dest: Path, branch: str, commit: str) -> None:
    root = exact_path(main, "add_worktree", "main")
    folder = exact_path(dest, "add_worktree", "dest")
    name = exact_text(branch, "add_worktree", "branch")
    revision = exact_text(commit, "add_worktree", "commit")
    _git(root, "worktree", "add", "-b", name, str(folder), revision)


def add_detached_worktree(main: Path, dest: Path, commit: str) -> None:
    """Adds a worktree at dest with HEAD detached at commit: it names no branch, so none is left to delete."""
    root = exact_path(main, "add_detached_worktree", "main")
    folder = exact_path(dest, "add_detached_worktree", "dest")
    revision = exact_text(commit, "add_detached_worktree", "commit")
    _git(root, "worktree", "add", "--detach", str(folder), revision)


def remove_own_worktree(main: Path, dest: Path) -> None:
    """Removes the one worktree at dest, by its own path, with its folder and its registration, and no other worktree.

    Force is for the worktree this caller created: it may hold the untracked files a case run writes, and it is the caller's
    own folder. Nothing is pruned: a registration of another folder is never touched.
    """
    root = exact_path(main, "remove_own_worktree", "main")
    folder = exact_path(dest, "remove_own_worktree", "dest")
    _git(root, "worktree", "remove", "--force", str(folder))


def remove_worktree(main: Path, dest: Path) -> None:
    """Removes the worktree without force: git refuses when it holds changes it would delete."""
    root = exact_path(main, "remove_worktree", "main")
    folder = exact_path(dest, "remove_worktree", "dest")
    _git(root, "worktree", "remove", str(folder))


def delete_branch(main: Path, branch: DeliveryBranch, tip: str) -> None:
    """Deletes refs/heads/<branch> only while it still points at tip, the commit the proof judged integrated.

    The branch is a DeliveryBranch, which only admission produces for a name that is not a protected trunk branch.
    """
    root = exact_path(main, "delete_branch", "main")
    admitted = exact(branch, DeliveryBranch, "delete_branch", "branch")
    name = exact_text(admitted.name, "delete_branch", "branch")
    proven = exact_text(tip, "delete_branch", "tip")
    _git(root, "update-ref", "-d", f"refs/heads/{name}", proven)


def _same_location(path: str, here: Path) -> bool:
    """True when the worktree at path is the checkout here. A worktree whose location cannot be resolved is not shown to be
    here, so it is kept: git still registers it with the branch."""
    try:
        return resolve_location(Path(path)) == here
    except OSError:
        return False


@refused_by_value
def checked_out_elsewhere(top: Path, branch: str) -> tuple[str, ...]:
    """The paths of the other worktrees that have refs/heads/<branch> checked out, from git's own worktree list."""
    root = exact_path(top, "checked_out_elsewhere", "top")
    name = exact_text(branch, "checked_out_elsewhere", "branch")
    completed = _git(root, "worktree", "list", "--porcelain")
    listed = holder_paths(completed.stdout.decode("utf-8"), name)
    here = resolve_location(root)
    return tuple(path for path in listed if not _same_location(path, here))


@refused_by_value
def dirty_paths(top: Path) -> tuple[str, ...]:
    """Paths with uncommitted changes or untracked files, one per path (no rename pairs)."""
    root = exact_path(top, "dirty_paths", "top")
    completed = _git(
        root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames"
    )
    return status_paths(completed.stdout.decode("utf-8"))


@refused_by_value
def untracked_paths(top: Path) -> tuple[str, ...]:
    """Paths git does not track and does not ignore, one per file."""
    root = exact_path(top, "untracked_paths", "top")
    completed = _git(root, "ls-files", "-z", "--others", "--exclude-standard")
    return nul_paths(completed.stdout.decode("utf-8"))


@refused_by_value
def worktree_listing(main: Path) -> str:
    """The text of git worktree list --porcelain -z of the repository the main checkout belongs to."""
    root = exact_path(main, "worktree_listing", "main")
    completed = _git(root, "worktree", "list", "--porcelain", "-z")
    return completed.stdout.decode("utf-8")


@refused_by_value
def counted_lane_facts(top: Path, trunk: str):
    """The facts the open limit counts lanes from: the worktree facts and the branch facts, read from three git listings
    (the worktrees, the local branch refs, and the local branch refs the trunk does not contain). With no trunk declared the
    merge status is taken against HEAD of the main checkout, the base an open without a declared trunk starts from. Exactly
    three processes; the parsing of their text is the adapter's, so the domain receives neutral facts only."""
    root = exact_path(top, "counted_lane_facts", "top")
    name = exact_text(trunk, "counted_lane_facts", "trunk")
    merged_into = f"refs/heads/{name}" if name else "HEAD"
    worktrees = _git(root, "worktree", "list", "--porcelain", "-z").stdout.decode(
        "utf-8"
    )
    branches = _git(root, "for-each-ref", "--format=%(refname)", "refs/heads")
    unmerged = _git(
        root,
        "for-each-ref",
        "--format=%(refname)",
        f"--no-merged={merged_into}",
        "refs/heads",
    ).stdout.decode("utf-8")
    held = frozenset(branch_names(unmerged))
    branch_facts = tuple(
        BranchFact(name=branch, holds=branch in held)
        for branch in branch_names(branches.stdout.decode("utf-8"))
    )
    facts = read_worktree_facts(worktrees, tuple(sorted(held)))
    if isinstance(facts, Refused):
        raise GitHooksError(facts.defects[0].what)
    return facts, branch_facts


@refused_by_value
def ignored_paths(top: Path) -> tuple[str, ...]:
    """Every ignored file, one per path. A folder is not collapsed: each file's own folder names decide whether it is a cache."""
    root = exact_path(top, "ignored_paths", "top")
    completed = _git(
        root,
        "ls-files",
        "-z",
        "--others",
        "--ignored",
        "--exclude-standard",
    )
    return nul_paths(completed.stdout.decode("utf-8"))


@refused_by_value
def unintegrated_commits(top: Path, trunk: str, branch: str) -> tuple[str, ...]:
    """Commits of the branch with no patch-equivalent commit on the trunk, as git cherry judges patches."""
    root = exact_path(top, "unintegrated_commits", "top")
    trunk_name = exact_text(trunk, "unintegrated_commits", "trunk")
    branch_name = exact_text(branch, "unintegrated_commits", "branch")
    completed = _git(root, "cherry", trunk_name, branch_name)
    return unintegrated_shas(completed.stdout.decode("utf-8"))


@refused_by_value
def merge_commits(top: Path, trunk: str, branch: str) -> tuple[str, ...]:
    """Merge commits of the branch that the trunk does not hold; git cherry never compares a merge."""
    root = exact_path(top, "merge_commits", "top")
    trunk_name = exact_text(trunk, "merge_commits", "trunk")
    branch_name = exact_text(branch, "merge_commits", "branch")
    completed = _git(root, "rev-list", "--merges", f"{trunk_name}..{branch_name}")
    return commit_words(completed.stdout.decode("utf-8"))


def _git(
    repository: Path, *args: str, expected: tuple[int, ...] = (0,)
) -> GitCompleted:
    completed = call_git(repository, args)
    if completed.returncode not in expected:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise GitHooksError(f"git {' '.join(args)} failed: {detail or 'no message'}")
    return completed
