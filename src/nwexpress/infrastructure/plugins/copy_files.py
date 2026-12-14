"""The files of one account copy as one read of the folder gave them."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CopyFiles:
    """The plain files of a copy by name with their bytes, and the names of the entries that are not plain files.

    Built only by read_copy, so the bytes that the lock comparison digests are the bytes the check judges.
    """

    files: dict[str, bytes]
    nested: tuple[str, ...]
