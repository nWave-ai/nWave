"""The effects of the storage decision: the kernel's mount table, the mount that holds a path, the free bytes of the
volume a path is on, and the bytes the per-user quota of that volume leaves free. The decisions over these values are
in policy and verdict.
"""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import sys
from pathlib import Path

from nwcore.domain.storage.mount import Mount, judged_mount, parse_mount_table


MOUNT_TABLE = Path("/proc/self/mountinfo")
# quotactl_fd(2) takes the descriptor of a file on the volume. Its number is the same on the architectures nWave runs on.
QUOTACTL_FD_NUMBER = {"x86_64": 443, "aarch64": 443}
# QCMD(Q_GETQUOTA, USRQUOTA): the block and inode limits and the usage of one user on a volume that has user quotas.
Q_GETQUOTA_USER = 0x800007 << 8


class _DiskQuota(ctypes.Structure):
    """struct if_dqblk: the limits and the usage of one user, in the kernel's layout."""

    _fields_ = [
        ("block_hard_limit_kib", ctypes.c_uint64),
        ("block_soft_limit_kib", ctypes.c_uint64),
        ("block_used_bytes", ctypes.c_uint64),
        ("inode_hard_limit", ctypes.c_uint64),
        ("inode_soft_limit", ctypes.c_uint64),
        ("inode_used", ctypes.c_uint64),
        ("block_time", ctypes.c_uint64),
        ("inode_time", ctypes.c_uint64),
        ("valid", ctypes.c_uint32),
    ]


def read_mount_table() -> str | None:
    """The kernel's mount table as text, or None where the operating system has none to read."""
    try:
        return MOUNT_TABLE.read_text(encoding="utf-8")
    except OSError:
        return None


def mount_holding(path: Path) -> Mount | None:
    """The mount whose file system decides path: the mount holding it, or for an overlay the mount of its upper directory.

    None when no table is readable, or when the mount that decides cannot be named; the verdict reports that as unverified.
    """
    text = read_mount_table()
    if text is None:
        return None
    return judged_mount(str(path.resolve()), parse_mount_table(text))


def free_bytes(path: Path) -> int:
    """The free bytes of the volume that holds path, or of the nearest existing folder above it."""
    return shutil.disk_usage(nearest_existing(path)).free


def user_quota_free_bytes(path: Path) -> int | None:
    """The bytes the per-user block quota of this account leaves free on the volume that holds path.

    None where no user block quota applies to that volume for this account: not Linux, an architecture whose
    quotactl_fd number is not known here, a volume without user quotas, or a kernel that refuses the query. The free
    space of the volume is not this number: the quota is the limit this account cannot exceed on a shared volume.
    """
    number = QUOTACTL_FD_NUMBER.get(platform.machine())
    if not sys.platform.startswith("linux") or number is None:
        return None
    descriptor = os.open(nearest_existing(path), os.O_RDONLY)
    try:
        limits = _DiskQuota()
        status = ctypes.CDLL(None, use_errno=True).syscall(
            number, descriptor, Q_GETQUOTA_USER, os.getuid(), ctypes.byref(limits)
        )
    finally:
        os.close(descriptor)
    if status != 0 or limits.block_hard_limit_kib == 0:
        return None
    return max(0, limits.block_hard_limit_kib * 1024 - limits.block_used_bytes)


def nearest_existing(path: Path) -> Path:
    current = path.resolve()
    while not current.exists() and current != current.parent:
        current = current.parent
    return current
