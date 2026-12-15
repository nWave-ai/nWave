"""A run's pack copy: the files of the plugin folder the run took at init, written into the run, read back, and digested.

The copy's folder and the name of the kit part that holds its digest are read from the location table of the run, so no folder
name is spelled here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.kit import part_fingerprint


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.infrastructure.workspace import Workspace


class PackStore:
    PART = LOCATIONS.segments("git.private.nwexpress.pack")[-1]

    def __init__(self, workspace: Workspace) -> None:
        self._state = workspace.state_directory

    def _folder(self) -> Path:
        return self._state.joinpath(*LOCATIONS.segments("git.private.nwexpress.pack"))

    def write(self, files: dict[str, bytes]) -> None:
        """Writes the copy of the plugin folder into the run: every file by its name."""
        self._state.joinpath(*LOCATIONS.segments("git.private.nwexpress.pack")).mkdir(
            parents=True, exist_ok=True
        )
        for name, content in files.items():
            (self._folder() / name).write_bytes(content)

    def files(self) -> dict[str, bytes]:
        """Every regular file of the copy, by name; an empty mapping when the copy has no folder."""
        folder = self._folder()
        if not folder.is_dir():
            return {}
        return {
            path.name: path.read_bytes()
            for path in sorted(folder.iterdir())
            if path.is_file()
        }

    def digest(self) -> str:
        """The digest of the copy now, the same fingerprint the kit record names for the pack part."""
        return part_fingerprint(self.files())
