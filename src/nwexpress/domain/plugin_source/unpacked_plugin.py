"""The plugin folder of an archive once unpacked: its plain files with their bytes, and the names of its nested entries.

The value keeps the bytes of every plain file, because the tree digest and the copy need them. The one check of a plugin folder
judges it through folder_contents, which gives the names of every file and the bytes of the TOML files only.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwexpress.domain.plugin_check.folder_contents import FolderContents


@dataclass(frozen=True)
class UnpackedPlugin:
    files: tuple[tuple[str, bytes], ...]
    nested: tuple[str, ...]

    def byte_map(self) -> dict[str, bytes]:
        return dict(self.files)

    def folder_contents(self) -> FolderContents:
        return FolderContents.from_files(self.byte_map(), self.nested)
