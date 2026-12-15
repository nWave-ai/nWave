"""Writes a case's input tree into a root, and records an output tree as (path, permission bits, SHA-256 of the bytes).

Only regular files are recorded. A link, a device or any other non-file entry is RunUnavailable, because the harness must
not silently skip an output. Empty folders are not recorded. A folder or file that cannot be read is RunUnavailable too.
"""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.equivalence.tree_entry import TreeEntry
from nwcore.ports.run_unavailable import RunUnavailable


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.domain.equivalence.input_file import InputFile


def materialise(root: Path, files: Iterable[InputFile]) -> RunUnavailable | None:
    for item in files:
        target = root.joinpath(*item.path.split("/"))
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(item.data)
        except OSError as error:
            return RunUnavailable(f"{item.path}: {error.strerror or error}")
    return None


def snapshot(root: Path) -> tuple[TreeEntry, ...] | RunUnavailable:
    entries: list[TreeEntry] = []
    failures: list[OSError] = []
    for directory, folders, names in os.walk(root, onerror=failures.append):
        for name in (*folders, *names):
            path = Path(directory, name)
            relative = path.relative_to(root).as_posix()
            try:
                status = os.lstat(path)
            except OSError as error:
                return RunUnavailable(f"{relative}: {error.strerror or error}")
            if stat.S_ISDIR(status.st_mode):
                continue
            if not stat.S_ISREG(status.st_mode):
                return RunUnavailable(
                    f"{relative} is not a regular file, and the harness records only files"
                )
            try:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError as error:
                return RunUnavailable(f"{relative}: {error.strerror or error}")
            entries.append(TreeEntry(relative, stat.S_IMODE(status.st_mode), digest))
    if failures:
        failed = failures[0]
        return RunUnavailable(
            f"{_where(root, failed.filename)}: {failed.strerror or failed}"
        )
    return tuple(sorted(entries, key=lambda entry: entry.path))


def _where(root: Path, filename) -> str:
    """The path a walk error names, relative to the root; the output tree itself when it names no path."""
    if not filename:
        return "the output tree"
    try:
        return Path(filename).relative_to(root).as_posix()
    except (TypeError, ValueError):
        return str(filename)
