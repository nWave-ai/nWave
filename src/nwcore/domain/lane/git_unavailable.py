"""The git executable cannot be started at all."""

from nwcore.domain.lane.git_hooks_error import GitHooksError


class GitUnavailable(GitHooksError):
    """The git executable cannot be started at all."""
