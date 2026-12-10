"""The folder that names one project: its repository folder name and a digest of its git common directory."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.storage.lane_layout import DIGEST_LENGTH, UNNAMED_REPOSITORY


_PROJECT_FOLDER_NAME = re.compile(rf".+-[0-9a-f]{{{DIGEST_LENGTH}}}")


def is_project_folder_name(name: str) -> bool:
    """True when a folder name has the shape ProjectFolder.of gives: a repository name, a dash and the digest. A folder of
    an earlier release has no such digest and is not the folder of a project."""
    return _PROJECT_FOLDER_NAME.fullmatch(name) is not None


if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class ProjectFolder:
    """The folder that names one project: its repository folder name and a digest of its git common directory."""

    name: str

    @classmethod
    def of(cls, git_common_directory: Path) -> ProjectFolder:
        """The project folder of the repository whose resolved git common directory is given.

        The caller resolves the path at the adapter boundary, so one repository reached through a symbolic link gets the
        same folder, and two repositories get two folders even when they share a folder name. This function reads no file.
        """
        repository = git_common_directory.parent
        digester = hashlib.sha256(str(git_common_directory).encode("utf-8"))
        digest = digester.hexdigest()
        name = repository.name or UNNAMED_REPOSITORY
        return cls(f"{name}-{digest[:DIGEST_LENGTH]}")
