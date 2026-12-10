"""A git or pre-commit effect of the lane could not run or failed; the message is the reason."""


class GitHooksError(Exception):
    """A git or pre-commit effect could not run or failed; the message is the reason."""
