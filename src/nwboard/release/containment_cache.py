"""ContainmentCache: git's answers to whether a published tag contains a commit's change, kept for the caller's lifetime.

A definite answer never changes, because tags and commits are immutable, so it is kept. An answer git could not give
is not kept. The cache belongs to its caller and is passed in: each board command makes its own and keeps it for as
long as the command runs. Nothing here is module state.
"""

from __future__ import annotations


class ContainmentCache:
    def __init__(self) -> None:
        self._answers: dict[tuple[str, str, str], bool] = {}

    def get(self, repository: str, tag: str, commit: str) -> bool | None:
        """The kept answer, or None when none is kept: the caller then asks git."""
        return self._answers.get((repository, tag, commit))

    def remember(self, repository: str, tag: str, commit: str, contained: bool) -> None:
        self._answers[(repository, tag, commit)] = contained
