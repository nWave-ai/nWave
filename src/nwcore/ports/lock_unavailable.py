"""The outcome of a lock attempt that does not wait: the lock cannot be taken for a reason other than another holder."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LockUnavailable:
    """The operating system's words for why the lock cannot be taken, for the caller to name."""

    reason: str
