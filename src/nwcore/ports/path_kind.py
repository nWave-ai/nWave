"""The kind of a path as the path-facts port reports it: absent, a link to nothing, a file, a folder, or something else."""

from __future__ import annotations

from enum import StrEnum


class PathKind(StrEnum):
    ABSENT = "absent"
    LINK = "link"
    FILE = "file"
    FOLDER = "folder"
    OTHER = "other"
