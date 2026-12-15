"""The lock port: a shared or an exclusive hold of one lock file, for the length of a with-block.

shared is taken by a read and exclusive by a record or a replay; both create the lock file when it is absent, as the engine's
own lock does. The port is the one place a workspace lock is taken, so a fake lock lets a run of the verbs need no real file.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from contextlib import AbstractContextManager


class LockPort(Protocol):
    def shared(self, path: str) -> AbstractContextManager[None]: ...

    def exclusive(self, path: str) -> AbstractContextManager[None]: ...
