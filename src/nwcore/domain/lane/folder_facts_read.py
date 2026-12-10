"""What one read of a lane temporary folder found: its size and its newest modification time, when every entry could be read.

A total is published only when nothing was missed. An entry that could not be read, or that changed while it was read, is named
in missed, and then the size and the newest time are None: a partial total is never a size of the folder.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FolderFactsRead:
    size_bytes: int | None
    newest: float | None
    missed: tuple[str, ...]
