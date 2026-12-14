"""The contents of a plugin folder: the names of its plain files, the bytes of its TOML files, and the names of its nested entries.

A plain file below skills/NAME/ is named by its relative path; only the SKILL.md of each skill has its bytes read, because the pack rules compare its frontmatter with the folder. Every plain file is named, because the file-name rule, the case-folding rule and the file limit judge every name. Only a TOML file
has its bytes read: the check decodes the manifest, the rows files and the flows, and no other file's bytes take part in any
decision, so the reader never reads them (a file the process cannot read is then no defect unless it is TOML). A TOML file whose
bytes could not be read is named with the reason in `unreadable`, and it is a defect of the check. A nested entry is the name of a
subfolder, a link or another entry that is not a plain file; the plugin format is flat, so a nested entry is a defect.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.domain.plugin_check.plugin_files import is_toml_name


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class FolderContents:
    names: tuple[str, ...]
    toml: tuple[tuple[str, bytes], ...]
    unreadable: tuple[tuple[str, str], ...]
    nested: tuple[str, ...]
    skill_documents: tuple[tuple[str, bytes], ...] = ()

    @staticmethod
    def from_files(
        files: Mapping[str, bytes], nested: tuple[str, ...] = ()
    ) -> FolderContents:
        """The contents of a folder whose plain files were already read: every name, and the bytes of the TOML files only."""
        return FolderContents(
            names=tuple(files),
            toml=tuple(
                (name, content) for name, content in files.items() if is_toml_name(name)
            ),
            unreadable=(),
            nested=nested,
            skill_documents=tuple(
                (name, content)
                for name, content in files.items()
                if name.startswith("skills/") and name.endswith("/SKILL.md")
            ),
        )

    def file(self, name: str) -> bytes:
        """The bytes of the named TOML file, or b'' when the folder holds none: a missing manifest reads as empty, which the
        manifest reader refuses."""
        for file_name, content in self.toml:
            if file_name == name:
                return content
        return b""

    def is_unreadable(self, name: str) -> bool:
        return any(file_name == name for file_name, _ in self.unreadable)
