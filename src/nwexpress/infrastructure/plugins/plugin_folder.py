"""The plugins a project loads: the plugins its lock names, each read from its copy in the account home.

The lock is the only source: a project loads the plugins its lock names and nothing else, and the package ships none. A plugin the
lock names is admitted from its account copy only when the copy's files digest to the tree digest the lock records (copy_defect);
a copy that differs, is missing or fails the check is a defect. The files of a copy are read once, and the bytes that are
compared with the lock are the bytes the one pure check judges, check_plugin_files, which is also the check of the plugin check
verb. Every defect of every plugin is collected, and the load is refused once with all of them. A plugin whose copy is the locked
copy but whose entry no person approved is read and kept waiting: it carries its reason, its flows are not offered, and the other
plugins keep loading.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_check.check_plugin_files import check_plugin_files
from nwexpress.domain.plugin_check.folder_contents import FolderContents
from nwexpress.domain.plugin_source.copy_admission import approval_defect, copy_defect
from nwexpress.domain.plugin_source.refused_lock import RefusedLock
from nwexpress.domain.refused_manifest import RefusedManifest
from nwexpress.infrastructure.plugin_source.lock_file_store import (
    LockFileStore,
    plugins_lock_path,
)
from nwexpress.infrastructure.plugin_source.plugin_folder_reader import (
    PluginFolderReader,
)
from nwexpress.infrastructure.plugins.account_copy_files import installed_folder
from nwexpress.infrastructure.plugins.loaded_plugin import LoadedPlugin
from nwexpress.infrastructure.plugins.plugin_folder_refusal import PluginFolderRefusal


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_source.lock_entry import LockEntry


def _judged_copy(
    home: Path, name: PluginName, entry: LockEntry
) -> LoadedPlugin | list[ManifestDefect]:
    """The locked plugin from its account copy when the copy is the one the lock records, or every defect of that copy."""
    copy = installed_folder(home, name.value, entry.version.value)
    if not copy.is_dir():
        return [
            ManifestDefect(
                what=f"the copy of the plugin {name.value} version {entry.version.value} is missing from the account folder",
                why="the project's lock names the plugin, and a plugin loads only from the copy its lock records",
                how=f"rerun nwave-ai plugin add {entry.repository.reference} {entry.commit.value}",
            )
        ]
    read = PluginFolderReader.read_copy(copy)
    if isinstance(read, ManifestDefect):
        return [read]
    mismatch = copy_defect(name, entry, read.files)
    checked = check_plugin_files(FolderContents.from_files(read.files, read.nested))
    if isinstance(checked, RefusedManifest):
        checked_defects = list(checked.defects)
        judged = None
    else:
        checked_defects = []
        judged = LoadedPlugin(
            name=name.value,
            version=entry.version.value,
            folder=copy,
            flows=checked.files.flow_names(),
        )
    defects = [*([mismatch] if mismatch is not None else []), *checked_defects]
    return defects if defects or judged is None else judged


def _admit_locked(
    home: Path, name: PluginName, entry: LockEntry
) -> LoadedPlugin | list[ManifestDefect]:
    """The locked plugin, usable or waiting for its approval, or every defect: the copy's and the missing approval's in one pass."""
    waiting = approval_defect(name, entry)
    judged = _judged_copy(home, name, entry)
    if isinstance(judged, list):
        return [*judged, *([waiting] if waiting is not None else [])]
    return judged if waiting is None else replace(judged, awaiting=waiting)


def read_plugins(project_root: Path, home: Path) -> list[LoadedPlugin]:
    """Every plugin a project loads: each plugin the project's lock names, admitted from its account copy.

    A lock refused at read, and every locked copy that is missing, differs from its lock or fails the check, is a defect of the one load.
    """
    lock = LockFileStore(plugins_lock_path(project_root)).read()
    if isinstance(lock, RefusedLock):
        raise PluginFolderRefusal(list(lock.defects))
    loaded: list[LoadedPlugin] = []
    defects: list[ManifestDefect] = []
    for name, entry in lock.entries:
        admitted = _admit_locked(home, name, entry)
        if isinstance(admitted, LoadedPlugin):
            loaded.append(admitted)
        else:
            defects.extend(admitted)
    if defects:
        raise PluginFolderRefusal(defects)
    return sorted(loaded, key=lambda plugin: plugin.name)
