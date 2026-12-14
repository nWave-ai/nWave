"""The disk adapter that reads a plugin folder into its contents: the one reader the plugin check and the loader use.

Every entry that is a plain file is named, by its path relative to the folder; a plain TOML file in the folder itself and the SKILL.md of each skill under skills/NAME/ have their bytes read, because only these are decoded or compared by the check. A
TOML file the process cannot read is listed with the reason, and the check refuses it. Every other entry (a subfolder other than skills/ and its one level of skill folders, a link, a
special file) is named as nested. A link is never followed. A folder whose listing or entries cannot be read is an UnlistableFolder
with the OS reason. The reader writes nothing and reads nothing outside the folder it is given.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_check.folder_contents import FolderContents
from nwexpress.domain.plugin_check.plugin_files import is_toml_name
from nwexpress.domain.plugin_check.unlistable_folder import UnlistableFolder
from nwexpress.infrastructure.plugins.copy_files import CopyFiles


if TYPE_CHECKING:
    from pathlib import Path


class PluginFolderReader:
    @staticmethod
    def read(folder: Path) -> FolderContents | UnlistableFolder:
        names: list[str] = []
        toml: list[tuple[str, bytes]] = []
        unreadable: list[tuple[str, str]] = []
        documents: list[tuple[str, bytes]] = []
        try:
            plain, nested = PluginFolderReader._classified(folder)
            for name, entry in plain:
                names.append(name)
                if "/" not in name and is_toml_name(name):
                    PluginFolderReader._read_toml(entry, toml, unreadable)
                elif name.startswith("skills/") and name.endswith("/SKILL.md"):
                    documents.append((name, entry.read_bytes()))
        except OSError as error:
            return UnlistableFolder(reason=error.strerror or type(error).__name__)
        return FolderContents(
            names=tuple(names),
            toml=tuple(toml),
            unreadable=tuple(unreadable),
            nested=tuple(nested),
            skill_documents=tuple(documents),
        )

    @staticmethod
    def read_copy(folder: Path) -> CopyFiles | ManifestDefect:
        """The plain files of a locked copy with their bytes, each read once, and the names of the entries that are not plain files.

        A copy that cannot be read is a defect, because a locked copy is loaded only when its files can be digested against the lock.
        """
        try:
            plain, nested = PluginFolderReader._classified(folder)
            files = {name: entry.read_bytes() for name, entry in plain}
        except OSError as error:
            return ManifestDefect(
                what=f"the copy at {folder} cannot be read ({error.strerror or type(error).__name__})",
                why="a locked copy is loaded only when its files can be read and digested against the lock",
                how="check the permissions of the copy folder, then rerun the same nwave-ai plugin add command",
            )
        return CopyFiles(files=files, nested=tuple(nested))

    @staticmethod
    def _classified(folder: Path) -> tuple[list[tuple[str, Path]], list[str]]:
        """The plain files of the folder in name order with their relative names, and the names of the entries that are not plain files.

        A link is never followed. One folder is descended into: skills/, one level of skill folders, each with its plain files; an entry
        below that is nested, as is every other folder.
        """
        plain: list[tuple[str, Path]] = []
        nested: list[str] = []
        for entry in sorted(folder.iterdir(), key=lambda path: path.name):
            if entry.is_symlink() or not entry.is_file():
                if entry.name == "skills" and entry.is_dir() and not entry.is_symlink():
                    PluginFolderReader._classify_skills(entry, plain, nested)
                else:
                    nested.append(entry.name)
            else:
                plain.append((entry.name, entry))
        return plain, nested

    @staticmethod
    def _classify_skills(
        skills: Path, plain: list[tuple[str, Path]], nested: list[str]
    ) -> None:
        for skill in sorted(skills.iterdir(), key=lambda path: path.name):
            relative = f"skills/{skill.name}"
            if skill.is_symlink() or not skill.is_dir():
                nested.append(relative)
                continue
            for entry in sorted(skill.iterdir(), key=lambda path: path.name):
                name = f"{relative}/{entry.name}"
                if entry.is_symlink() or not entry.is_file():
                    nested.append(name)
                else:
                    plain.append((name, entry))

    @staticmethod
    def _read_toml(
        entry: Path,
        toml: list[tuple[str, bytes]],
        unreadable: list[tuple[str, str]],
    ) -> None:
        try:
            toml.append((entry.name, entry.read_bytes()))
        except OSError as error:
            unreadable.append((entry.name, error.strerror or type(error).__name__))
