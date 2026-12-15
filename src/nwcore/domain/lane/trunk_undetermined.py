"""The trunk of the lane cannot be determined; the message says what is missing or what the name cannot be."""

from nwcore.domain.lane.git_diff_error import GitDiffError


class TrunkUndetermined(GitDiffError):
    """The trunk cannot be determined; the message says what is missing or what it cannot be."""
