"""Writes one document atomically: the marked document of its body (see marked_document), through the one atomic writer.

The mechanics (temporary file, sync, rename, directory-descriptor confinement) belong to nwcore.adapters.atomic_writes.write_atomic;
this class only composes the marker. A process stopped before the rename leaves the previous document unchanged and its
temporary file in the directory. The document is created with permission 0o644 (subject to the umask), as before.

Not claimed: durability after a power loss (no fsync of the directory), and any platform without directory file
descriptors. No legacy document uses this writer in this slice.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nwcore.domain.documents.marked_document as marked
from nwcore.adapters.atomic_writes import write_atomic


if TYPE_CHECKING:
    from pathlib import Path


class DocumentWriter:
    MARKER = marked.MARKER

    def write(self, root: Path, relative: str, body: bytes) -> None:
        write_atomic(
            root / relative,
            marked.marked_document(self.MARKER, body),
            mode=0o644,
        )
