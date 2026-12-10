"""The one way the lane runs git: through the git port, with the repository given as git -C and the process
environment inherited, as the lane has always run it. A git that cannot start raises GitUnavailable, and one stopped at
TIMEOUT_S raises GitHooksError; both carry the reason as their message. A hostile argument is returned as ArgumentRefused.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.git_adapter import GitAdapter
from nwcore.domain.arguments.checks import exact_texts, refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.git_completed import GitCompleted
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.lane.git_unavailable import GitUnavailable
from nwcore.git.git_run import GitTimedOut, GitUnstarted


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.ports.git_port import GitPort


TIMEOUT_S = 300
_GIT: GitPort = GitAdapter()


@refused_by_value
def call_git(repository: Path, arguments: tuple[str, ...]) -> GitCompleted:
    """Runs git -C repository with arguments, and returns its exit code, stdout and stderr as bytes."""
    root = exact_path(repository, "call_git", "repository")
    words = exact_texts(arguments, tuple, "call_git", "arguments")
    result = _GIT.run(
        None,
        ("-C", str(root), *words),
        environment=None,
        encoding=None,
        timeout=TIMEOUT_S,
        stdin=b"",
    )
    if isinstance(result, GitUnstarted):
        raise GitUnavailable(f"git cannot be run: {result.reason}")
    if isinstance(result, GitTimedOut):
        raise GitHooksError(
            f"git {' '.join(arguments)} did not finish within {result.seconds} seconds"
        )
    return GitCompleted(result.code, result.stdout, result.stderr)
