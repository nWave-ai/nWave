"""The effects of a RAM temporary folder: the facts it is judged by, its creation with the run's marker, its removal, and the
sweep of folders whose runner is gone.

This is the only module of the placement package that reads the mount table, the memory, the folders and the process table.
It writes the marker of a run's folder; every read of a marker goes through the shared reader of nwcore's storage adapters.
It reuses the owners of the other facts: the memory reader of the capacity module and the volume reader of the storage module.
Paths cross the module boundary as text; this module is the one that turns them into paths.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from nwave_ai.testrun.capacity import available_memory_mb
from nwave_ai.testrun.temporary.folder_fact import FolderFact
from nwave_ai.testrun.temporary.ram_facts import RamFacts
from nwave_ai.testrun.temporary.sweep import stale_folders
from nwcore.adapters.storage.ram_test_root_reader import marker_in, nearest_marker
from nwcore.domain.storage.ram_test_root_marker import (
    MARKER_FILE_NAME,
    RamTestRootMarker,
)
from nwcore.storage.volume import free_bytes, mount_holding, user_quota_free_bytes


MIB = 1 << 20
FOLDER_PREFIX = "nwave-tests-"


def folder_bytes(folder: str) -> int:
    """The bytes a RAM folder holds, as the RAM mount charges them: the blocks of every entry under it, the folder included.

    A file that a run removes while this reads is counted as gone, not as an error.
    """
    total = 0
    for entry in (folder, *_entries_under(folder)):
        try:
            total += os.lstat(entry).st_blocks * 512
        except FileNotFoundError:
            continue
    return total


def _entries_under(folder: str) -> list[str]:
    found: list[str] = []
    for directory, names, files in os.walk(folder):
        found.extend(os.path.join(directory, name) for name in (*names, *files))
    return found


def read_user_quota_free_mib(folder: str) -> int | None:
    """The MiB the user's quota leaves free on folder's volume; None where the folder is gone or no user quota applies."""
    path = Path(folder)
    if not path.is_dir():
        return None
    quota = user_quota_free_bytes(path)
    return None if quota is None else quota // MIB


def read_ram_facts(folder: str) -> RamFacts:
    """The facts of folder: whether it exists, its mount type, the memory available, the mount's free space and the free
    space the user's quota leaves on the mount."""
    path = Path(folder)
    present = path.is_dir()
    mount = mount_holding(path) if present else None
    return RamFacts(
        folder=folder,
        present=present,
        fstype=None if mount is None else mount.fstype,
        memory_available_mib=available_memory_mb() or 0,
        mount_free_mib=free_bytes(path) // MIB if present else 0,
        user_quota_free_mib=read_user_quota_free_mib(folder),
    )


def create_run_folder(ram_root: str, min_free_mib: int) -> str:
    """A new folder under ram_root that holds the marker of this process; raises OSError when it cannot be made."""
    folder = Path(tempfile.mkdtemp(prefix=FOLDER_PREFIX, dir=ram_root))
    marker = RamTestRootMarker(owner_pid=os.getpid(), min_free_mib=min_free_mib)
    (folder / MARKER_FILE_NAME).write_text(
        json.dumps(marker.to_document()), encoding="utf-8"
    )
    return str(folder)


def remove_run_folder(folder: str) -> None:
    """Removes a run's RAM folder and everything in it; a folder already gone is not an error."""
    shutil.rmtree(folder, ignore_errors=True)


DISK_PREFIX = "nwave-tests-disk-"
DISK_FOLDER_UNDER_HOME = Path(".cache", "nwave", "test-run-disk")


def create_disk_run_folder(base: str) -> str:
    """A new folder under base on the disk, for a run whose temporary files are not on RAM; raises OSError when it cannot be made."""
    Path(base).mkdir(parents=True, exist_ok=True)
    return tempfile.mkdtemp(prefix=DISK_PREFIX, dir=base)


def remove_disk_run_folder(folder: str) -> None:
    """Removes a run's disk folder and everything in it; a folder already gone is not an error."""
    shutil.rmtree(folder, ignore_errors=True)


def read_marked_root(folder: str) -> tuple[RamTestRootMarker | None, int]:
    """The marker of the nearest folder at or above folder that holds one (None when none does), and the free bytes of
    folder's volume, read for admitting a test run."""
    path = Path(folder)
    return nearest_marker(path), free_bytes(path)


def sweep_dead_folders(ram_root: str) -> None:
    """Removes the marked folders under ram_root whose owning process is no longer alive."""
    root = Path(ram_root)
    facts = _marked_folders(root)
    alive = frozenset(
        owner for owner in {fact.owner_pid for fact in facts} if _alive(owner)
    )
    for name in stale_folders(facts, alive):
        remove_run_folder(str(root / name))


def _marked_folders(root: Path) -> tuple[FolderFact, ...]:
    if not root.is_dir():
        return ()
    found: list[FolderFact] = []
    for child in sorted(root.iterdir()):
        marker = marker_in(child) if child.is_dir() else None
        if marker is not None:
            found.append(FolderFact(name=child.name, owner_pid=marker.owner_pid))
    return tuple(found)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
