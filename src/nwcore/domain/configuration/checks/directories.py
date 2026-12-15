"""The reason a configured directory is not repository-relative: the one test of a directory value, shared by every key that
names one. Each key keeps its own refusal wording; the test of the value is here, once.
"""

from nwcore.paths.local_path import local_path


NOT_TEXT = "not-text"
NOT_REPOSITORY_RELATIVE = "not-repository-relative"


def directory_reason(value: object) -> str | None:
    """NOT_TEXT when the value is not a string, NOT_REPOSITORY_RELATIVE when it is text that is not a repository-relative
    directory, and None when it is one."""
    if not isinstance(value, str):
        return NOT_TEXT
    if not local_path(value):
        return NOT_REPOSITORY_RELATIVE
    return None
