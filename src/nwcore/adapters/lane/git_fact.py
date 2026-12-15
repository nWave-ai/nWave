"""The one git read the lane's fact readers make: git -C top with the arguments, through call_git. A git that cannot run or
is stopped raises GitDiffError with the reason; a hostile argument is returned as ArgumentRefused.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.adapters.lane.git_call import call_git
from nwcore.domain.arguments.checks import exact_text, exact_texts, refused_by_value
from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.domain.lane.git_hooks_error import GitHooksError


@refused_by_value
def read_git(top: str, arguments: tuple[str, ...]):
    """Runs git -C top with arguments: the completed run, or GitDiffError with the reason it did not run."""
    text = exact_text(top, "read_git", "top")
    words = exact_texts(arguments, tuple, "read_git", "arguments")
    try:
        return call_git(Path(text), words)
    except GitHooksError as error:
        raise GitDiffError(str(error)) from None
