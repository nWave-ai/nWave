"""Pin a declared executable by its descriptor: walk the path one name at a time without following a link, and hold the
file a run starts.

Each name is opened relative to the directory above it, a link at any step is refused, and the held file is the one a
run executes. On Windows the path is checked name by name for reparse points, and the file is held open for the run.
Status reads of a name go through the name-status port; nothing here starts a process or words a refusal.
"""

from __future__ import annotations

import errno
import os
import stat
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.host_platform import host_capability
from nwcore.adapters.name_status import OsNameStatus
from nwcore.adapters.windows_nt import FILE_ATTRIBUTE_REPARSE_POINT
from nwcore.domain.platform.folder_kind import FolderKind
from nwcore.paths.component_fact import ComponentFact
from nwcore.paths.file_identity import file_identity, same_file
from nwcore.paths.path_flavour import on_windows
from nwcore.paths.windows_declared_status import windows_declared_status
from nwcore.paths.windows_facts import WindowsFacts


if TYPE_CHECKING:
    from nwcore.ports.name_status_port import NameStatusPort


def _path_flag():
    """O_PATH: a reference that needs search permission on each directory, not read permission on the
    file, so an execute-only executable is reachable. Where the platform has no O_PATH the open needs
    read permission. Read at call time, so a platform without the flag still imports this module."""
    return getattr(os, "O_PATH", os.O_RDONLY)


def _no_follow():
    return getattr(os, "O_NOFOLLOW", 0) | _path_flag()


def _descriptor_walk_supported():
    """Whether a name can be opened relative to a directory descriptor without following a symlink: the one platform decision."""
    return host_capability().folder is FolderKind.DESCRIPTORS


_BY_ERRNO = {
    errno.ENOENT: "missing",
    errno.ELOOP: "symlink",
    errno.ENOTDIR: "not_directory",
    errno.EACCES: "no_access",
    errno.EPERM: "no_access",
}


def _entry(parent, name):
    """(status, descriptor) for one name under an open directory: no symlink is followed, and the
    descriptor refers to the entry itself. Without O_PATH the open needs read permission, so an EACCES
    there is not_readable; with O_PATH an EACCES means the directory cannot be searched (no_access)."""
    try:
        descriptor = os.open(name, _no_follow(), dir_fd=parent)
    except OSError as error:
        if error.errno == errno.EACCES and not hasattr(os, "O_PATH"):
            return "not_readable", None
        return _BY_ERRNO.get(error.errno, "unreadable"), None
    if stat.S_ISLNK(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        return "symlink", None
    return "ok", descriptor


def _open_by_descriptors(root, relative):
    """(status, descriptor) for a declared executable, walking the path one name at a time. The
    descriptor is the file a run executes."""
    parts = relative.split("/")
    try:
        current = os.open(root, _path_flag() | getattr(os, "O_DIRECTORY", 0))
    except OSError as error:
        return _BY_ERRNO.get(error.errno, "unreadable"), None
    opened = [current]
    try:
        for part in parts[:-1]:
            status, child = _entry(current, part)
            if child is None:
                return ("symlink_directory" if status == "symlink" else status), None
            opened.append(child)
            if not stat.S_ISDIR(os.fstat(child).st_mode):
                return "not_directory", None
            current = child
        status, descriptor = _entry(current, parts[-1])
        if descriptor is None:
            return status, None
        mode = os.fstat(descriptor).st_mode
        if not stat.S_ISREG(mode):
            os.close(descriptor)
            return "missing", None
        if mode & 0o111:
            return "ok", descriptor
        os.close(descriptor)
        return "not_executable", None
    finally:
        for descriptor in opened:
            os.close(descriptor)


def open_declared(root, relative, names: NameStatusPort):
    """(status, descriptor) for a declared executable. The descriptor is the file a run starts.

    A platform without descriptor-relative no-follow opens cannot pin the file it checks, so it is
    refused with no_descriptor_walk and no handle: the examiner never checks a path by name and then
    runs it by name. status is ok or the cause of the refusal; the handle is None unless ok.
    """
    if on_windows():
        return open_declared_windows(root, relative, names)
    if not _descriptor_walk_supported():
        return "no_descriptor_walk", None
    return _open_by_descriptors(root, relative)


def _windows_name(names: NameStatusPort, path):
    """A ComponentFact for one name on Windows, or the status of why the name cannot be read."""
    try:
        status = names.lstat(path)
    except OSError as error:
        return _BY_ERRNO.get(error.errno, "unreadable")
    attributes = getattr(status, "st_file_attributes", 0)
    return ComponentFact(
        is_reparse=bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT),
        is_directory=stat.S_ISDIR(status.st_mode),
        is_regular=stat.S_ISREG(status.st_mode),
    )


def _windows_facts(root, relative, names: NameStatusPort):
    """The WindowsFacts of a declared path, or the status of the first name that cannot be read."""
    parts = relative.split("/")
    current = Path(root)
    directories = []
    for part in parts[:-1]:
        current = current / part
        found = _windows_name(names, current)
        if isinstance(found, str):
            return found
        if found.is_reparse:
            return "reparse_point"
        directories.append(found)
    final = _windows_name(names, current / parts[-1])
    if isinstance(final, str):
        return final
    return WindowsFacts(tuple(directories), final, parts[-1].lower().endswith(".exe"))


def windows_unchanged(root, relative, first, names: NameStatusPort):
    """'ok' when the path still names the file held as first, with no reparse point; else the refusal status."""
    facts = _windows_facts(root, relative, names)
    if isinstance(facts, str):
        return facts
    decided = windows_declared_status(facts)
    if decided != "ok":
        return decided
    if not same_file(first, file_identity(names.lstat(Path(root) / relative))):
        return "changed"
    return "ok"


def open_declared_windows(root, relative, names: NameStatusPort):
    """(status, handle) for a declared executable on Windows. The name is checked for reparse points and the file is
    opened and held for the run with no share mode of its own. A real Windows run observed that the holding process
    could not rename or delete the file, and that an open for writing by that process was allowed; another process was
    not tested (see the Windows guarantee the examiner states).
    """
    facts = _windows_facts(root, relative, names)
    if isinstance(facts, str):
        return facts, None
    decided = windows_declared_status(facts)
    if decided != "ok":
        return decided, None
    try:
        handle = os.open(
            Path(root) / relative, os.O_RDONLY | getattr(os, "O_BINARY", 0)
        )
    except OSError as error:
        return _BY_ERRNO.get(error.errno, "unreadable"), None
    return "ok", handle


def declared_status(root, relative):
    status, handle = open_declared(root, relative, OsNameStatus())
    if isinstance(handle, int):
        os.close(handle)
    return status
