"""The default lock adapter: a lock on a lock file, shared or exclusive, created when absent and released with the block.

The file is opened read-write and created when it does not exist (the same open the engine's own lock uses). On POSIX nothing is
written to it. On Windows one NUL byte is written once, when the file is empty, because msvcrt locks a byte range of the file. A
failure to open it or to take the lock is FileAccessFailed, raised before the block runs, so no write follows it. A
failure to release it is LockReleaseFailed, raised after the block ran: the work under the lock may already have been written,
and the refusal says so. A caller that passes its own lock port replaces this adapter without a change in nwcore.

The lock the host offers is read from nwcore.domain.platform through host_capability: flock on POSIX; on Windows the byte-range
lock of msvcrt, which has no shared mode, so a shared request takes the exclusive lock (stricter, never weaker); a host with neither
refuses the lock with its own words.

try_exclusive is the attempt that does not wait: it yields None while the lock is held, and a LockAttempt otherwise, so a tool
refuses at once with its own words. The platform call that takes a lock is imported where it is used.
"""

from __future__ import annotations

import errno
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.host_platform import host_capability
from nwcore.domain.platform.lock_family import LockFamily
from nwcore.ports.file_access_failed import FileAccessFailed, os_reason
from nwcore.ports.lock_busy import LockBusy
from nwcore.ports.lock_release_failed import LockReleaseFailed
from nwcore.ports.lock_unavailable import LockUnavailable


if TYPE_CHECKING:
    from collections.abc import Iterator

    from nwcore.ports.lock_attempt import LockAttempt


# The Windows errors a locking call returns while another process holds the byte range.
_WINDOWS_BUSY = (errno.EACCES, errno.EAGAIN, errno.EDEADLK)
# How often a waiting Windows lock asks again: the byte-range call has no blocking form.
_WINDOWS_POLL_SECONDS = 0.05


class FileLock:
    @contextmanager
    def shared(self, path: str) -> Iterator[None]:
        with _held(path, shared=True):
            yield

    @contextmanager
    def exclusive(self, path: str) -> Iterator[None]:
        with _held(path, shared=False):
            yield


@contextmanager
def _held(path: str, *, shared: bool) -> Iterator[None]:
    try:
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    except OSError as error:
        raise FileAccessFailed("lock", path, os_reason(error)) from error
    try:
        try:
            _flock_waiting(descriptor, shared=shared)
        except OSError as error:
            raise FileAccessFailed("lock", path, os_reason(error)) from error
        yield
    finally:
        _release(descriptor, path)


@contextmanager
def try_exclusive(path: str, *, mode: int) -> Iterator[LockAttempt | None]:
    """Hold the exclusive lock on path without waiting. The folder and the file are created when absent; the file is opened
    with mode.

    Yields None while the lock is held. When it is not, yields LockBusy (another holder has it) or LockUnavailable (the folder,
    the file or the lock failed, with the operating system's words), holds nothing, and the block must not write.
    """
    descriptor: int | None = None
    acquiring = False
    family = host_capability().lock
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR, mode)
        if family is LockFamily.BYTE_RANGE:
            _windows_prepare(descriptor)
        acquiring = True
        _flock_nowait(descriptor, family)
    except OSError as error:
        if descriptor is not None:
            os.close(descriptor)
        yield (
            LockBusy()
            if _is_busy(error, acquiring, family)
            else LockUnavailable(str(error))
        )
        return
    try:
        yield None
    finally:
        os.close(descriptor)


def _is_busy(error: OSError, acquiring: bool, family: LockFamily) -> bool:
    if isinstance(error, BlockingIOError):
        return True
    return (
        family is LockFamily.BYTE_RANGE and acquiring and error.errno in _WINDOWS_BUSY
    )


def _windows_prepare(descriptor: int) -> None:
    """The byte the Windows locking call takes its range from: written once, when the file is empty."""
    if os.fstat(descriptor).st_size == 0:
        os.write(descriptor, b"\0")
    os.lseek(descriptor, 0, os.SEEK_SET)


def _flock_waiting(descriptor: int, *, shared: bool) -> None:
    family = host_capability().lock
    if family is LockFamily.ADVISORY:
        import fcntl

        fcntl.flock(descriptor, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        return
    if family is LockFamily.BYTE_RANGE:
        _windows_wait(descriptor)
        return
    raise OSError(errno.ENOSYS, "this platform offers no file lock")


def _windows_wait(descriptor: int) -> None:
    """Takes the exclusive byte-range lock, asking again until the other holder lets go. A shared request also takes this lock."""
    import msvcrt

    _windows_prepare(descriptor)
    while True:
        try:
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        except OSError as error:
            if error.errno not in _WINDOWS_BUSY:
                raise
            time.sleep(_WINDOWS_POLL_SECONDS)
            continue
        return


def _flock_nowait(descriptor: int, family: LockFamily) -> None:
    if family is LockFamily.BYTE_RANGE:
        import msvcrt

        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        return
    if family is LockFamily.ADVISORY:
        import fcntl

        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return
    raise OSError(errno.ENOSYS, "this platform offers no file lock")


def _release(descriptor: int, path: str) -> None:
    try:
        os.close(descriptor)
    except OSError as error:
        raise LockReleaseFailed(path, os_reason(error)) from error
