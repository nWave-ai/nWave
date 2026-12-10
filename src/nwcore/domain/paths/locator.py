"""A locator is a file path with an optional line suffix: ``path:line``."""

import posixpath


def split_locator(locator: str) -> tuple[str, str]:
    """The posix-normalized file of a locator and its line suffix (empty when absent)."""
    path, _, line = locator.partition(":")
    return posixpath.normpath(path), line
