"""The outcome of a lock attempt that does not wait: another holder has the lock."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LockBusy:
    """Another holder has the lock: a caller that gets this holds nothing and must not write under the lock."""
