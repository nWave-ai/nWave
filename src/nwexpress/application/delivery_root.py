"""Admits the root of a delivery command or raises its refusal; the git reads sit behind nwcore.adapters.lane.hook_git.

Called before any write, hook installation or record, so a refused root is left exactly as it was. A root is also
admitted when it is a linked worktree of the anchor's repository at the base commit the workspace recorded: the
probe's pre-feature copy. The facts are gathered here and the decision is the domain's (prefeature_copy). A read that
fails there means the root is not judged a copy, so it keeps today's refusal text.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.adapters.lane import hook_git as git_hooks
from nwcore.adapters.lane import worktree_git
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwexpress.configuration.admission_vocabulary import SCOPE_DELIVERY_ROOT
from nwexpress.domain.delivery_root import MARKER_KEY, RootFacts, root_refusal
from nwexpress.domain.prefeature_copy import PrefeatureFacts, is_prefeature_copy
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.admission_tables import precondition_table


def require_delivery_root(
    root: Path, *, anchor: str | None, command: str, base: str | None = None
) -> None:
    """Raises the refusal when root is neither a worktree the lane open command made nor a linked worktree, or is not the root
    init ran in; a linked worktree of the anchor's repository at the base commit is admitted as the pre-feature copy."""
    try:
        top = git_hooks.toplevel(root)
        marker = None if top is None else git_hooks.clone_marker(top, MARKER_KEY)
        linked = top is not None and git_hooks.is_linked_worktree(top)
    except GitHooksError as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the root {root} cannot be checked as a delivery worktree or clone: {error}",
            why="a delivery admits only a worktree the lane open command made or a git linked worktree; without a readable git directory the tool cannot tell those from the primary checkout",
            how=f"make {root} a readable git work tree (git -C {root} status must succeed), or open the delivery lane with 'nwexpress lane open --repo-root <your checkout> --feature <name> --base HEAD', then run {command} from inside it",
        ) from None
    facts = RootFacts(
        root=str(root.resolve() if top is None else top),
        marked=top is not None and marker == str(top),
        anchor=anchor,
        linked=linked,
        prefeature=top is not None and _is_prefeature(top, linked, anchor, base),
    )
    refusal = root_refusal(
        facts, command=command, table=precondition_table(SCOPE_DELIVERY_ROOT)
    )
    if refusal is not None:
        raise refusal


def is_prefeature_root(root: Path, anchor: str, base: str) -> bool:
    """True when root is the workspace's own pre-feature copy: a linked worktree of the anchor's repository at the base commit.
    Used by the run resolver, so the copy a probe runs in is located at the clone the run was initialized in."""
    try:
        top = git_hooks.toplevel(root)
        linked = top is not None and git_hooks.is_linked_worktree(top)
    except GitHooksError:
        return False
    return top is not None and _is_prefeature(top, linked, anchor, base)


def _is_prefeature(
    top: Path, linked: bool, anchor: str | None, base: str | None
) -> bool:
    if not linked or anchor is None or base is None:
        return False
    return is_prefeature_copy(
        PrefeatureFacts(
            linked=linked,
            root_common=_common_directory(top),
            anchor_common=_common_directory(Path(anchor)),
            head_detached=_head_detached(top),
            head=_head(top),
            base=base,
        )
    )


def _common_directory(path: Path) -> str | None:
    try:
        return str(worktree_git.common_directory(path))
    except GitHooksError:
        return None


def _head(path: Path) -> str | None:
    try:
        return worktree_git.resolve_commit(path, "HEAD")
    except GitHooksError:
        return None


def _head_detached(path: Path) -> bool:
    """True when HEAD names no branch. A read that fails is not detached, so it never widens admission."""
    try:
        return worktree_git.current_branch(path) is None
    except GitHooksError:
        return False
