"""The HEAD and branch answers of one checkout, read once at the point a command needs them and passed on as a value (t-1158).

read_head asks git for the branch and for the commit HEAD names, in the order the base asked them. The result is an immutable
value: no reader can ask git again through it. A command that needs the answers reads them once and hands the value to each
later reader as an argument; the value dies with the command that made it, so no answer outlives that command. A command that
changes git state itself must read again (the value is not a view of the repository).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.adapters.git_query import head_commit_answer
from nwcore.adapters.lane import worktree_git
from nwcore.adapters.lane.git_call import TIMEOUT_S
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.git.git_run import GitNotRun


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.git.git_run import GitResult


@dataclass(frozen=True)
class HeadRead:
    """The answers of one read of a checkout: git's answer for the commit HEAD names, and the branch it names (None when HEAD
    is detached). branch_error is the message of a branch read that failed; a reader that needs the branch raises it."""

    checkout: Path
    answer: GitResult | GitNotRun
    branch: str | None
    branch_error: str | None

    def head_commit(self) -> str | None:
        """The commit HEAD names, or None when it names no commit or git gave no answer."""
        if isinstance(self.answer, GitNotRun) or self.answer.code != 0:
            return None
        return self.answer.stdout.decode("utf-8").strip()

    def detached(self) -> bool:
        """True when HEAD names no branch. A branch read that failed is not detached, so it never widens admission."""
        return self.branch_error is None and self.branch is None

    def branch_name(self) -> str | None:
        """The branch the checkout has checked out; raises GitHooksError with the message of a read that failed."""
        if self.branch_error is not None:
            raise GitHooksError(self.branch_error)
        return self.branch


def read_head(checkout: Path) -> HeadRead:
    """The HEAD and branch answers of the checkout, asked of git now: the branch first, then the commit, as the base asked."""
    try:
        branch = worktree_git.current_branch(checkout)
        branch_error = None
    except GitHooksError as error:
        branch, branch_error = None, str(error)
    return HeadRead(
        checkout=checkout,
        answer=head_commit_answer(checkout, TIMEOUT_S),
        branch=branch,
        branch_error=branch_error,
    )
