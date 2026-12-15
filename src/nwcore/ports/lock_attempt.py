"""The outcome of a lock attempt that does not wait: LockBusy when another holder has the lock, LockUnavailable when it cannot be taken for another reason."""

from __future__ import annotations

from nwcore.ports.lock_busy import LockBusy
from nwcore.ports.lock_unavailable import LockUnavailable


LockAttempt = LockBusy | LockUnavailable
