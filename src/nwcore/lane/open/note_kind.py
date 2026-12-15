"""The kinds of note a successful open carries: a warning the flavour prints, with the facts it words it with."""

from __future__ import annotations

from enum import Enum


class NoteKind(Enum):
    FILESYSTEM_UNVERIFIED = "filesystem-unverified"
    LEGACY_FOLDER = "legacy-folder"
