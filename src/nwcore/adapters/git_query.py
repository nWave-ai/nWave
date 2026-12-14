"""Git queries a tool makes of its repository: one read that yields the output or the reason it failed, the refusal a tool builds
from a failed read, and whether a folder sits in a Git worktree.

Every git process starts in nwcore.git.invoke; this module adds the failure wording and the worktree test. The caller states the
environment git runs under, the exit codes it accepts, the input it sends, and the words of its refusal, so no tool word enters
here. The worktree test reads the folder and the environment it is given, never the process environment itself.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.git.failure import failure_text
from nwcore.git.git_run import GitNotRun, GitResult
from nwcore.git.invoke import invoke
from nwcore.ports.git_answer import GitAnswer
from nwcore.ports.git_failed import GitFailed
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.ports.git_read import GitRead
    from nwcore.result.outcome import Refused


def git_read(
    repository: str | Path | None,
    arguments: tuple[str, ...],
    *,
    environment: Mapping[str, str] | None,
    allowed: tuple[int, ...] = (0,),
    stdin: bytes | None = None,
) -> GitRead:
    """One git call: its answer when it finished with an allowed code, or the reason it failed."""
    result = invoke(repository, arguments, environment=environment, stdin=stdin)
    if isinstance(result, GitNotRun) or result.code not in allowed:
        return GitFailed(failure_text(result))
    return GitAnswer(result.code, result.stdout)


def git_output(  # noqa: PLR0913 - each value is a caller decision: repository, argv, environment, refusal, codes, input
    repository: str | Path | None,
    arguments: tuple[str, ...],
    *,
    environment: Mapping[str, str] | None,
    how: str,
    what: str | None = None,
    allowed: tuple[int, ...] = (0,),
    stdin: bytes | None = None,
) -> Built[bytes] | Refused:
    """The standard output of one git call, or the refusal that names the failed call, its cause and the caller's how.

    what names the refusal; by default it is the call, "InputUnreadable: git " and its arguments."""
    read = git_read(
        repository, arguments, environment=environment, allowed=allowed, stdin=stdin
    )
    if isinstance(read, GitFailed):
        name = (
            what if what is not None else "InputUnreadable: git " + " ".join(arguments)
        )
        return checked(None, (Defect(name, read.reason, how),))
    return Built(read.stdout)


def in_worktree(root: str | Path, environ: Mapping[str, str]) -> bool:
    """Whether root sits in a Git worktree: GIT_DIR is set in the given environment, or root or an ancestor holds a `.git`
    entry (a directory, or a file in a worktree), and git accepts the folder as a repository."""
    if not (environ.get("GIT_DIR") or _marker_above(root)):
        return False
    return isinstance(
        git_read(root, ("rev-parse", "--git-dir"), environment=None), GitAnswer
    )


def _marker_above(root: str | Path) -> bool:
    start = Path(root or ".").resolve()
    return any((directory / ".git").exists() for directory in (start, *start.parents))


def head_commit_answer(repository: Path, timeout: int) -> GitResult | GitNotRun:
    """The answer git gives for the commit HEAD names in repository, under the caller's git timeout in seconds: the raw
    answer, so each reader keeps the way it always read a git that cannot run or runs too long (t-1142, round 5)."""
    return invoke(
        None,
        ("-C", str(repository), "rev-parse", "--verify", "--quiet", "HEAD^{commit}"),
        environment=None,
        timeout=timeout,
        stdin=b"",
    )
