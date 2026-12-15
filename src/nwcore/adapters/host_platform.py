"""Reads the facilities of the running host, then asks nwcore.domain.platform what they allow.

The facts are read at each call, so a platform that changes its facilities between calls (a test that removes one) is seen as it is.
Only this module asks the operating system what it offers; the adapters that open, rename and lock files ask host_capability.
"""

from __future__ import annotations

import ctypes
import os

from nwcore.domain.platform.platform_capability import PlatformCapability
from nwcore.domain.platform.platform_facts import PlatformFacts


def host_facts() -> PlatformFacts:
    return PlatformFacts(
        directory_flag=hasattr(os, "O_DIRECTORY"),
        no_follow_flag=hasattr(os, "O_NOFOLLOW"),
        descriptor_relative=_descriptor_functions() <= set(os.supports_dir_fd),
        handle_calls=hasattr(ctypes, "WinDLL"),
        flock_available=_importable("fcntl"),
        byte_range_available=_importable("msvcrt"),
    )


def host_capability() -> PlatformCapability:
    return PlatformCapability.of(host_facts())


def _descriptor_functions() -> frozenset[object]:
    """The functions the no-follow walk uses, each of which must accept a directory descriptor on this host. os.replace is
    not listed in os.supports_dir_fd on POSIX although it takes a directory descriptor (the same renameat call as os.rename),
    so os.rename stands for the rename."""
    return frozenset({os.open, os.link, os.stat, os.unlink, os.rename, os.mkdir})


def _importable(name: str) -> bool:
    try:
        __import__(name)
    except ImportError:
        return False
    return True
