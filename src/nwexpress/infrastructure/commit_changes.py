"""The files that differ between two commits as the prose decision reads them, and the files git could not give."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.file_change import FileChange
    from nwcore.review.file_reason import FileReason


@dataclass(frozen=True)
class CommitChanges:
    files: tuple[FileChange, ...]
    unread: tuple[FileReason, ...]
