"""The account copies of plugins as files: where a plugin version's copy lives, and the plain files it holds.

The folder is the home's plugins folder, the plugin name and the version, as the installer writes it. The files are read as bytes by
name; a link is never followed, and a copy that cannot be read is a defect, not an exception.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.infrastructure.plugin_source.plugin_folder_reader import (
    PluginFolderReader,
)


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_version import PluginVersion


def installed_folder(home: Path, name: str, version: str) -> Path:
    """The folder the installer writes a plugin's copy into: the home's plugins folder, the name and the version."""
    return home.joinpath(*LOCATIONS.segments("home.plugins"), name, version)


def plain_file_bytes(copy: Path) -> dict[str, bytes] | ManifestDefect:
    """The bytes of every plain file of a copy, by name; the view of the one folder reader that the status verb needs."""
    read = PluginFolderReader.read_copy(copy)
    return read if isinstance(read, ManifestDefect) else read.files


class AccountCopyReader:
    """Reads the copy of one plugin version from the account home: its files, None when there is no folder, or the defect of an unreadable one."""

    def __init__(self, home: Path) -> None:
        self._home = home

    def read(
        self, name: PluginName, version: PluginVersion
    ) -> dict[str, bytes] | ManifestDefect | None:
        folder = installed_folder(self._home, name.value, version.value)
        return plain_file_bytes(folder) if folder.is_dir() else None
