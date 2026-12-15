"""Makes a git work tree carry its commit hooks: the commit-msg and pre-commit hooks a declaring config installs.

The decision and the writes are nwcore's (nwcore.lane.open.system_ports.install_hooks); this module turns each refusal it
returns into the WHAT, WHY and HOW a person reads. A delivery worktree shares the hook directory of the main checkout, so
one installation serves every worktree.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters import pre_commit_install
from nwcore.lane.open.hook_report import HookReport
from nwcore.lane.open.refusal_kind import RefusalKind
from nwcore.lane.open.system_ports import install_hooks
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.lane.open.lane_refused import LaneRefused


def ensure_hooks(root: Path) -> HookReport:
    """Installs the two hooks in a git work tree that declares them; any other root is reported, never changed."""
    reported = install_hooks(root, pre_commit_install.install)
    if isinstance(reported, HookReport):
        return reported
    raise hook_refusal(reported()) from None


def hook_refusal(refused: LaneRefused) -> Refusal:
    """The WHAT, WHY and HOW of a commit-hook refusal the install returned."""
    kind = refused.kind
    if kind is RefusalKind.HOOKS_UNREADABLE:
        root = refused.fact("root")
        return Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the commit hooks of {root} cannot be checked: {refused.fact('error')}",
            why="without a readable hook state the tool cannot tell whether commits in this work tree are checked",
            how=f"make {root} a readable git work tree (git -C {root} status must succeed), then run this command again",
        )
    if kind is RefusalKind.HOOKS_INSTALLER_MISSING:
        root = refused.fact("root")
        return Refusal(
            refusal_id=RefusalId.MISSING_FACT,
            what=f"the commit hooks of {root} cannot be installed: pre_commit is not importable by {refused.fact('interpreter')}",
            why="a commit in a work tree without the commit-msg and pre-commit hooks is not checked by the commit rules, so a delivery must not start there",
            how="install pre-commit into that Python, or run this command with the Python of the repository .venv, which has it, then run the command again",
        )
    if kind is RefusalKind.HOOKS_PATH_SET_AT_INSTALL:
        root = refused.fact("root")
        value = refused.fact("value")
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the commit hooks cannot be installed in {root}: core.hooksPath is set to {value}",
            why="git ignores the hook directory of a work tree whose core.hooksPath is set, so a commit there would skip the commit rules",
            how=f"git -C {root} config --unset-all core.hooksPath (or git config --global --unset-all core.hooksPath for a global setting), then run this command again",
        )
    if kind is RefusalKind.HOOKS_INSTALL_FAILED:
        root = refused.fact("root")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"pre-commit install failed in {root}",
            why=f"pre-commit reported: {refused.fact('last_line')}",
            how=f"run 'python -m pre_commit install -t pre-commit -t commit-msg' in {root} with the Python of the repository .venv, fix the error it shows, then run this command again",
        )
    if kind is RefusalKind.HOOKS_NOT_WRITTEN:
        root = refused.fact("root")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"pre-commit install in {root} did not write both hook files",
            why="a commit-msg or pre-commit file without the pre-commit marker would let commits skip the commit rules",
            how=f"remove the commit-msg and pre-commit files in the hook directory of {root} that pre-commit did not write, then run this command again",
        )
    raise ValueError(
        f"WHAT: {kind.value} is not a commit-hook refusal. WHY: only the hook refusals are worded here. "
        "HOW: call this function with the refusal the hook install returned."
    )
