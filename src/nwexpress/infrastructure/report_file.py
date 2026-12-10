"""The report a command writes at its declared path: removed before the command runs, read after it.

Removing the file first means that a report from an earlier run can never answer for this one; a command that
stops before it writes is seen as having written no report. This adapter is the only reader of a report file.
"""

from __future__ import annotations

import contextlib
import os
import secrets
import shutil
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from nwcore.junit.no_report import NoReport
from nwcore.junit.parse_report import parse_report
from nwcore.junit.unreadable_report import UnreadableReport
from nwexpress.domain.declared_path import DeclaredPath
from nwexpress.domain.file_location import FileLocation


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.junit.report_outcome import ReportOutcome


# A folder of the delivery is entered only as a folder, never through a link: a symbolic link refuses the open (ELOOP)
# and a regular file refuses it (ENOTDIR).
_FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _nothing() -> None:
    """The default between-walk-and-write seam: a placement with no interference."""


class ReportFile:
    @staticmethod
    def remove(root: Path, declared: str) -> None:
        target = root / DeclaredPath.parse(declared).text
        if target.is_file():
            target.unlink()

    @staticmethod
    def read(root: Path, declared: str) -> ReportOutcome:
        target = root / DeclaredPath.parse(declared).text
        if not target.is_file():
            return NoReport()
        try:
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            return UnreadableReport(f"the file cannot be read as text: {error}")
        return parse_report(text)

    @staticmethod
    def locate(root: Path, declared: str) -> FileLocation:
        """Where the declared path leads: a file inside the root, no file, or outside the root.

        A name with '..' or an absolute path is outside. A link is followed before the comparison, so a link inside the
        root that leads out is outside too.
        """
        try:
            text = DeclaredPath.parse(declared).text
        except ValueError:
            return FileLocation.OUTSIDE
        base = root.resolve()
        target = (root / text).resolve()
        if not target.is_relative_to(base):
            return FileLocation.OUTSIDE
        return FileLocation.PRESENT if target.is_file() else FileLocation.MISSING

    @staticmethod
    def leaves_or_links(root: Path, declared: str) -> bool:
        """Whether the declared relative path, walked from the root part by part, meets a link or resolves outside the root.

        The caller refuses a name that is absolute or names a parent only after this walk has answered, so the walk runs first; the
        walk only reads the file system, which an application decision never does, so the answer is taken here.
        """
        current = root
        for part in PurePosixPath(declared).parts:
            current = current / part
            if current.is_symlink():
                return True
        return not current.resolve().is_relative_to(root.resolve())

    @staticmethod
    def written_at(root: Path, declared: str) -> bool:
        """Whether a file is at the declared relative path under the root, as the command left it."""
        return (root / declared).is_file()

    @staticmethod
    def remove_at(root: Path, declared: str) -> None:
        """Removes the file at the declared relative path under the root when one is there; the caller has refused a path that leaves
        the root or passes a link, so the removal cannot reach a file outside it."""
        target = root / declared
        if target.is_file():
            target.unlink()

    @staticmethod
    def bytes_of(root: Path, declared: str) -> bytes | None:
        """The file's bytes, or None when no file is there; an unreadable file raises OSError for the caller to name."""
        target = root / DeclaredPath.parse(declared).text
        if not target.is_file():
            return None
        return target.read_bytes()

    @staticmethod
    def keep(root: Path, declared: str, directory: Path, name: str) -> Path:
        """Copies the report at the declared path into the directory under the given name, and returns the copy's path."""
        source = root / DeclaredPath.parse(declared).text
        directory.mkdir(parents=True, exist_ok=True)
        kept = directory / name
        shutil.copyfile(source, kept)
        return kept

    @staticmethod
    def place_if_absent(
        source: Path,
        root: Path,
        declared: str,
        *,
        between_walk_and_write: Callable[[], None] = _nothing,
    ) -> bool:
        """Writes the kept report to the declared results path when nothing is there yet, and returns True when it wrote.

        Every write is made relative to a directory descriptor opened for the folder it lands in, walking the declared
        parents from the delivery root with no-follow opens, so a link anywhere on the path refuses the walk and no file
        is created through it. Never overwrites: the entry is checked with no-follow, and published with a hard link,
        which fails when the name exists, so a file created after the check is kept as it is. The bytes are the kept
        copy's, byte for byte. The copy is made under a unique temporary name in the same folder and removed in every
        case, so a failure leaves no partial file under the declared name; an OSError is raised for the caller to name.

        ``between_walk_and_write`` runs after the walk, before the write. It exists so a test can replace a folder by a
        link at that point; the write still lands in the folder the walk opened.
        """
        *parents, name = DeclaredPath.parse(declared).text.split("/")
        data = source.read_bytes()
        root_descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        opened = [root_descriptor]
        try:
            directory = root_descriptor
            for part in parents:
                directory = ReportFile._enter(directory, part, opened)
            between_walk_and_write()
            if ReportFile._entry_exists(directory, name):
                return False
            temporary = f".{name}.{secrets.token_hex(8)}.placing"
            descriptor = os.open(
                temporary,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o666,
                dir_fd=directory,
            )
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(data)
                try:
                    os.link(
                        temporary,
                        name,
                        src_dir_fd=directory,
                        dst_dir_fd=directory,
                        follow_symlinks=False,
                    )
                except FileExistsError:
                    return False
            finally:
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(temporary, dir_fd=directory)
            return True
        finally:
            for descriptor in reversed(opened):
                os.close(descriptor)

    @staticmethod
    def _enter(directory: int, part: str, opened: list[int]) -> int:
        """The descriptor of one parent folder, opened no-follow relative to its parent; a missing folder is made first."""
        try:
            child = os.open(part, _FOLDER, dir_fd=directory)
        except FileNotFoundError:
            os.mkdir(part, dir_fd=directory)
            child = os.open(part, _FOLDER, dir_fd=directory)
        opened.append(child)
        return child

    @staticmethod
    def _entry_exists(directory: int, name: str) -> bool:
        """Whether anything is at the name, a link included; the check does not follow a link."""
        try:
            os.stat(name, dir_fd=directory, follow_symlinks=False)
        except FileNotFoundError:
            return False
        return True
