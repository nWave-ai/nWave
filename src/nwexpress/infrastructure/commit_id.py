"""The one check of a revision before a git call takes it from the workspace or from history.

A value recorded by hand can look like a git option (`--output=PATH`). Git reads such a value as an option and may write the
file it names, so every revision a git call takes is resolved here to a commit of the repository first, and only the full id
that comes back is passed on. The name is resolved after `--end-of-options`, and a value that starts with a dash is refused
before git sees it.

This module is the one owner of the git calls the nwexpress readers make with the nwcore port. git_in returns the finished
git call as bytes; a git that could not start raises the original OSError and a git that did not finish raises
subprocess.TimeoutExpired, the exceptions those readers have always let escape. git_text returns the text of a successful
call and raises GitDiffError with the words the trunk reads have always used.
"""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING, Final

from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.git.git_run import GitTimedOut, GitUnstarted
from nwcore.git.invoke import invoke


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.git.git_run import GitResult, GitRun


TIMEOUT_SECONDS: Final = 60


def completed_git(run: GitRun, argv: list[str]) -> GitResult[bytes]:
    """The finished git call. A git that could not start or did not finish raises what it raised before the shared port."""
    if isinstance(run, GitUnstarted):
        raise run.error if run.error is not None else OSError(run.reason)
    if isinstance(run, GitTimedOut):
        raise subprocess.TimeoutExpired(argv, run.seconds)
    return run


def git_in(directory: Path, *arguments: str, timeout: float) -> GitResult[bytes]:
    """The finished git call in directory, its output as bytes; see completed_git for the exceptions it raises."""
    return completed_git(
        invoke(
            None,
            ("-C", str(directory), *arguments),
            environment=None,
            timeout=timeout,
            stdin=b"",
        ),
        ["git", "-C", str(directory), *arguments],
    )


def git_text(directory: Path, *arguments: str, timeout: float) -> str:
    """The standard output of a git call in directory as text; GitDiffError with the trunk words when git exits non-zero."""
    completed = git_in(directory, *arguments, timeout=timeout)
    if completed.code != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise GitDiffError(
            f"git {' '.join(arguments)} failed: {detail or 'no message'}"
        )
    return completed.stdout.decode("utf-8", errors="replace")


def commit_of(top: Path, revision: str) -> str:
    """The full id of the commit that revision names in the repository at top; GitDiffError when it names none."""
    refused = GitDiffError(f"'{revision}' is not a commit of the repository")
    if not revision or revision.startswith("-"):
        raise refused
    completed = git_in(
        top,
        "rev-parse",
        "--verify",
        "--quiet",
        "--end-of-options",
        f"{revision}^{{commit}}",
        timeout=TIMEOUT_SECONDS,
    )
    if completed.code != 0:
        raise refused
    return completed.stdout.decode("utf-8", errors="replace").strip()
