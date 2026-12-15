"""Reclaims one finished delivery. The facts come from git and the decision is the pure one in nwcore.lane; this
module sequences the effects and turns every blocker into a Refusal that says what failed, why, and how to fix it.

The branch is admitted before any other fact is read: a protected trunk branch (the --trunk argument, or the trunk the
configuration names, default master) cannot become a DeliveryBranch, so it cannot reach the deletion. Order of the
removal: the worktree first (git refuses it without force when it holds changes), then the branch at the tip that was
proven integrated (update-ref with the old value), then the workspace folder. Nothing is removed while any blocker
stands; all blockers are reported in one pass.

assess_worktree is the decision alone: it reads the facts and returns the blockers without removing anything, so a
measurement can ask what would block a worktree without deleting it.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.lane import hook_git as git_hooks
from nwcore.adapters.lane import lane_removal, worktree_git
from nwcore.domain.lane.blocker import Blocker
from nwcore.domain.lane.blocker_kind import BlockerKind
from nwcore.domain.lane.blockers import blockers_of
from nwcore.domain.lane.branch import DeliveryBranch
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.storage.lane_temporary_folder import LaneTemporaryFolder
from nwcore.domain.storage.project_folder import ProjectFolder
from nwcore.lane.open.system_ports import legacy_warnings, remove_lane_folder
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.declared_tiers import cache_folder_declared
from nwexpress.infrastructure.lane_settings import configured_trunk
from nwexpress.infrastructure.rebuildable_caches import load_declared_patterns
from nwexpress.infrastructure.workspace import Workspace


if TYPE_CHECKING:
    from nwcore.domain.lane.reclaim_rules import RebuildableRules


DEFAULT_TRUNK = "master"


@dataclass(frozen=True)
class ReclaimOutcome:
    removed: tuple[str, ...]
    refusals: tuple[Refusal, ...]
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Removable:
    """A linked worktree that every condition admits: its branch is admitted and proven integrated at tip."""

    top: Path
    main: Path
    branch: DeliveryBranch
    tip: str
    notes: tuple[str, ...]


@dataclass(frozen=True)
class Blocked:
    """A linked worktree that at least one condition refuses; every refusal names what failed, why and how."""

    refusals: tuple[Refusal, ...]
    notes: tuple[str, ...]


def reclaim_delivery(
    workspace_directory: Path,
    state: Path,
    decision: Path,
    trunk: str,
    rules: RebuildableRules,
    home: Path,
) -> ReclaimOutcome:
    workspace = Workspace(workspace_directory, state, decision)
    if not workspace.is_initialized():
        raise Refusal(
            refusal_id=RefusalId.MISSING_FACT,
            what=f"{workspace_directory} is not an initialized workspace",
            why="reclaim removes the delivery a workspace records, and only a workspace names one",
            how="give the workspace folder of a delivery that was started with nwexpress init",
        )
    baseline = BaselineStore(workspace).read()
    if not baseline.is_available or baseline.top is None:
        raise Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=f"the workspace {workspace_directory} records no delivery worktree: {baseline.reason}",
            why="without the worktree on record reclaim cannot tell which folder and branch belong to this delivery",
            how="remove the folder and its branch by hand after checking them with git worktree list, or reclaim a workspace that was initialized from a delivery worktree",
        )
    top = Path(baseline.top)
    if not top.is_dir():
        raise Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=f"the delivery worktree {top} recorded by the workspace is missing",
            why="reclaim removes the worktree and its branch, and neither can be checked without the folder",
            how=f"remove that registration by its own path with git -C <main checkout> worktree remove --force {top} if git still lists it, then check the branch with git branch --list, and remove {workspace_directory} by hand",
        )
    verdict = assess_worktree(top, trunk, rules, home)
    if isinstance(verdict, Blocked):
        return ReclaimOutcome(
            removed=(), refusals=verdict.refusals, notes=verdict.notes
        )
    branch = verdict.branch.name
    project = ProjectFolder.of(worktree_git.common_directory(verdict.main))
    cache = cache_folder_declared(top, home)
    legacy_notes = legacy_warnings(cache, top.name, project)
    folder = LaneTemporaryFolder.for_lane(cache, project, top.name)
    folder_removed = _remove_lane_folder(folder)
    record_existed = workspace_directory.is_dir()
    try:
        lane_removal.remove_lane(verdict.main, top, verdict.branch, verdict.tip)
    except (GitHooksError, OSError) as error:
        raise Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"reclaim stopped while removing the delivery in {top}: {error}",
            why="the steps before this one completed, so what remains is listed by git worktree list and git branch --list",
            how=f"check the worktree and the branch {branch} with git, remove what is left by hand, then remove {workspace_directory}",
        ) from None
    if workspace_directory.is_dir():
        shutil.rmtree(workspace_directory)
    return ReclaimOutcome(
        removed=(
            *((f"lane temporary folder {folder.path}",) if folder_removed else ()),
            f"worktree {top}",
            f"branch {branch}",
            *((f"run record {workspace_directory}",) if record_existed else ()),
        ),
        refusals=(),
        notes=(*legacy_notes, *verdict.notes),
    )


def _remove_lane_folder(folder: LaneTemporaryFolder) -> bool:
    """Removes the lane temporary folder before anything else of the lane; True when it existed and is now gone.

    It goes first so that a folder that cannot be removed refuses the reclaim while the worktree, the branch and the
    workspace are still in place: nothing else of the lane is removed when this one fails.
    """
    if not folder.path.exists():
        return False
    try:
        remove_lane_folder(folder)
    except OSError as error:
        raise Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"reclaim cannot remove the lane temporary folder {folder.path}: {error.strerror or error}",
            why="the folder keeps bytes on the shared volume, and reclaim removes nothing else of the lane until that folder is gone",
            how=f"remove {folder.path} by hand after checking it, then run lane reclaim again",
        ) from None
    return True


def assess_worktree(
    top: Path,
    trunk: str,
    rules: RebuildableRules,
    home: Path,
) -> Removable | Blocked:
    """Decides whether the linked worktree at top may be removed with its branch; removes nothing.

    Raises Refusal for a precondition that cannot be judged at all (not a linked worktree, a detached HEAD, an unknown
    trunk, an unreadable repository). Every other unmet condition is a refusal in the returned Blocked.
    """
    notes: tuple[str, ...] = ()
    try:
        if not git_hooks.is_linked_worktree(top):
            raise Refusal(
                refusal_id=RefusalId.POLICY_REFUSED,
                what=f"{top} is not a linked worktree, so reclaim will not remove it",
                why="the primary checkout is the single writer of the trunk and is never removed by reclaim",
                how=f"reclaim only the delivery worktrees that nwexpress lane open made; {top} is left as it is",
            )
        main = worktree_git.common_directory(top).parent
        branch = worktree_git.current_branch(top)
        if branch is None:
            head = worktree_git.resolve_commit(top, "HEAD")
            assert head is not None
            raise Refusal(
                refusal_id=RefusalId.POLICY_REFUSED,
                what=f"the worktree {top} has a detached HEAD, so it names no branch to prove integrated",
                why="reclaim proves that the branch's commits are on the trunk, and a detached HEAD has no branch to prove",
                how=f"archive the commit first with git -C {top} tag reclaim-archive-{head[:12]} {head}, then remove the worktree and its workspace by hand; reclaim keeps refusing a detached HEAD",
            )
        if worktree_git.resolve_commit(top, trunk) is None:
            raise Refusal(
                refusal_id=RefusalId.DANGLING_REFERENCE,
                what=f"the trunk {trunk} names no commit of the repository",
                why="reclaim judges integration against the trunk it is given, and an unknown trunk proves nothing",
                how="give the trunk branch of the repository, for example --trunk master, then run lane reclaim again",
            )
        declared = load_declared_patterns(main, home)
        notes = tuple(declared.note.splitlines()) if declared.note else ()
        rules = rules.with_patterns(declared.patterns)
        protected = frozenset({trunk, configured_trunk(main, home) or DEFAULT_TRUNK})
        admitted = DeliveryBranch.admit(branch, protected)
        tip = worktree_git.resolve_commit(top, f"refs/heads/{branch}")
        facts = lane_removal.read_facts(top, trunk, branch)
    except GitHooksError as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the delivery in {top} cannot be read from git: {error}",
            why="reclaim removes nothing it cannot prove safe to remove",
            how=f"make {top} a readable git worktree (git -C {top} status must succeed), then run lane reclaim again",
        ) from None
    blockers = blockers_of(facts, rules)
    if isinstance(admitted, Blocker):
        blockers = (admitted, *blockers)
    if blockers or not isinstance(admitted, DeliveryBranch):
        return Blocked(
            refusals=tuple(
                _refusal_of(blocker, top, branch, trunk, main) for blocker in blockers
            ),
            notes=notes,
        )
    assert tip is not None
    return Removable(top=top, main=main, branch=admitted, tip=tip, notes=notes)


def _refusal_of(
    blocker: Blocker, top: Path, branch: str, trunk: str, main: Path
) -> Refusal:
    if blocker.kind is BlockerKind.PROTECTED:
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the delivery branch {blocker.subject} is a protected trunk branch, so reclaim will not delete it",
            why="deleting that branch would delete the trunk ref itself, and every delivery integrates into the trunk",
            how=f"move the delivery's work to a branch of its own with git -C {top} switch -c <new branch name> (this leaves {blocker.subject} untouched), then run lane reclaim again",
        )
    if blocker.kind is BlockerKind.CHECKED_OUT:
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the delivery branch {branch} is checked out in another worktree at {blocker.subject}",
            why="git refuses to delete a branch that a worktree has checked out, and deleting it here would leave that worktree on a branch that no longer exists",
            how=f"remove that worktree with git -C {main} worktree remove {blocker.subject} after checking it holds nothing to keep, then run lane reclaim again",
        )
    if blocker.kind is BlockerKind.DIRTY:
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the worktree {top} holds the uncommitted or untracked file {blocker.subject}",
            why="removing the worktree deletes this file, and no commit of the branch holds it",
            how=f"commit {blocker.subject} on {branch} or remove it, then run lane reclaim again",
        )
    if blocker.kind is BlockerKind.IGNORED:
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the ignored path {blocker.subject} in {top} is not a rebuildable path",
            why="git removes ignored files silently with the worktree, so this path would be lost",
            how=f"move {blocker.subject} out of the worktree, or, if a person can regenerate it, add its folder name or its root-relative path prefix to rebuildable_caches.txt (nwcore/adapters/lane) or declare its pattern in lanes.disposable, then run lane reclaim again",
        )
    if blocker.kind is BlockerKind.UNINTEGRATED:
        short = blocker.subject[:12]
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"commit {short} of {branch} is not integrated into {trunk}",
            why="no patch-equivalent commit holds that work on the trunk, so removing the branch would lose it",
            how=f"cherry-pick {short} onto {trunk} in the main checkout, then run lane reclaim again",
        )
    short = blocker.subject[:12]
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=f"merge commit {short} of {branch} is not held by {trunk}",
        why="git cherry does not compare merge commits, so the trunk may lack the work the merge brings",
        how=f"merge {branch} into {trunk} in the main checkout, or make the delivery linear, then run lane reclaim again",
    )
