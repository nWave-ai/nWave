"""A git fact the lane could not read: the message says why. Every failure of a read raises it; nothing is an empty fact."""


class GitDiffError(Exception):
    """A git fact could not be read; the message says why."""
