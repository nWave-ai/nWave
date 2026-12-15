"""The lock file of a project: .nwave/plugins.lock.json at the repository root, read as a lock and written whole in one step.

The path is the configuration's repository root, found the way the configuration reader finds it (the main checkout for a linked
worktree). A missing file is an empty lock. The text is the sorted-key, two-space JSON with LF endings and one final newline. The
write goes through the one atomic writer, so a reader sees the old document or the new one. A file that does not parse as a lock
is refused with its path in every defect, and it is not rewritten.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from nwcore.adapters.atomic_writes import write_atomic
from nwcore.configuration.configuration_locations import ConfigurationLocations
from nwcore.domain.location.common_locations import COMMON_LOCATIONS
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_source.lock_document import document_of, lock_from_document
from nwexpress.domain.plugin_source.plugin_lock import PluginLock
from nwexpress.domain.plugin_source.refused_lock import RefusedLock


if TYPE_CHECKING:
    from pathlib import Path


LOCK_MODE = 0o644


def plugins_lock_path(project_root: Path) -> Path:
    """The lock file of the project at this root: under the repository root the configuration reader resolves."""
    repository_root = ConfigurationLocations.of(project_root).repository_root
    return repository_root.joinpath(
        *COMMON_LOCATIONS.segments("configuration.plugins_lock")
    )


class LockFileStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> PluginLock | RefusedLock:
        if not self._path.exists():
            return PluginLock()
        try:
            document = json.loads(self._path.read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as error:
            return RefusedLock((self._unreadable(error),))
        read = lock_from_document(document)
        if isinstance(read, RefusedLock):
            return RefusedLock(tuple(self._located(defect) for defect in read.defects))
        return read

    def write(self, lock: PluginLock) -> None:
        text = json.dumps(document_of(lock), sort_keys=True, indent=2) + "\n"
        write_atomic(self._path, text.encode("utf-8"), mode=LOCK_MODE)

    def raw(self) -> bytes | None:
        """The bytes of the lock file, or None when there is no file."""
        return self._path.read_bytes() if self._path.is_file() else None

    def restore(self, raw: bytes | None) -> None:
        """Puts the lock file back exactly as raw says: those bytes, or no file."""
        if raw is None:
            self._path.unlink(missing_ok=True)
        else:
            write_atomic(self._path, raw, mode=LOCK_MODE)

    def _unreadable(self, error: Exception) -> ManifestDefect:
        return ManifestDefect(
            what=f"the lock file {self._path} does not read as a plugin lock: the file is not a readable JSON document ({error})",
            why="the lock records every added plugin's source and digests, and a rewrite would lose them",
            how=f"repair or remove {self._path}, then rerun the same nwave-ai plugin add command",
        )

    def _located(self, defect: ManifestDefect) -> ManifestDefect:
        return ManifestDefect(
            what=f"the lock file {self._path}: {defect.what}",
            why=defect.why,
            how=defect.how,
        )
