"""Git as a process boundary for nwwork: the nwcore git port's values, mapped to the refusals this tool prints."""

from __future__ import annotations

import locale
import os
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwwork.domain.worktree_listing import parse_worktree_listing


if TYPE_CHECKING:
    from nwcore.git.git_run import GitResult
    from nwwork.domain.worktree import Worktree


def _run(cwd: Path, *arguments: str) -> GitResult[str] | Refused:
    from nwcore.git.environment import without_git_variables
    from nwcore.git.git_run import GitTimedOut, GitUnstarted
    from nwcore.git.invoke import invoke

    result = invoke(
        cwd,
        arguments,
        environment=without_git_variables(os.environ),
        encoding=locale.getpreferredencoding(False),
    )
    if isinstance(result, GitUnstarted):
        return refuse(
            f"GitUnavailable: git {' '.join(arguments)}",
            f"git could not be started: {result.reason}",
            "Install git and make it available on PATH, then run the command again.",
        )
    if isinstance(result, GitTimedOut):
        return refuse(
            f"GitTimedOut: git {' '.join(arguments)}",
            f"git did not finish within {result.seconds} seconds",
            "Run the command again; a repeated stall means git itself is stuck.",
        )
    return result


def _failure(arguments: tuple[str, ...], completed: GitResult[str]) -> Refused:
    message = completed.stderr.strip() or "git printed no message"
    return refuse(
        f"GitFailed: git {' '.join(arguments)} exited {completed.code}",
        f"git said: {message}",
        "Fix the condition git reports, then run the command again.",
    )


def main_checkout(cwd: Path) -> Built[Path] | Refused:
    arguments = ("rev-parse", "--path-format=absolute", "--git-common-dir")
    completed = _run(cwd, *arguments)
    if isinstance(completed, Refused):
        return completed
    if completed.code != 0:
        return refuse(
            f"NotInRepository: {cwd}",
            "The work record belongs to a git repository, and this folder is not inside one.",
            "Run nwwork inside the project repository.",
        )
    return Built(Path(completed.stdout.strip()).parent)


def worktrees(root: Path) -> Built[tuple[Worktree, ...]] | Refused:
    arguments = ("worktree", "list", "--porcelain")
    completed = _run(root, *arguments)
    if isinstance(completed, Refused):
        return completed
    if completed.code != 0:
        return _failure(arguments, completed)
    return Built(parse_worktree_listing(completed.stdout))


def commit_of(root: Path, ref: str) -> Built[str | None] | Refused:
    arguments = ("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    completed = _run(root, *arguments)
    if isinstance(completed, Refused):
        return completed
    if completed.code == 0:
        return Built(completed.stdout.strip())
    if completed.code == 1:
        return Built(None)
    return _failure(arguments, completed)


def ref_exists(root: Path, ref: str) -> Built[bool] | Refused:
    arguments = ("show-ref", "--verify", "--quiet", ref)
    completed = _run(root, *arguments)
    if isinstance(completed, Refused):
        return completed
    if completed.code == 0:
        return Built(True)
    if completed.code == 1:
        return Built(False)
    return _failure(arguments, completed)


def ignored(root: Path, path: str) -> Built[bool] | Refused:
    arguments = ("check-ignore", "--quiet", "--", path)
    completed = _run(root, *arguments)
    if isinstance(completed, Refused):
        return completed
    if completed.code == 0:
        return Built(True)
    if completed.code == 1:
        return Built(False)
    return _failure(arguments, completed)


def add_worktree(
    root: Path, branch: str, path: Path, tip: str
) -> Built[None] | Refused:
    arguments = ("worktree", "add", "-b", branch, str(path), tip)
    completed = _run(root, *arguments)
    if isinstance(completed, Refused):
        return completed
    if completed.code != 0:
        return _failure(arguments, completed)
    return Built(None)
