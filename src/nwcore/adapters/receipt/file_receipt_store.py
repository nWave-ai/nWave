"""The file receipt store: one receipt document per subject, written whole through the atomic writer at the location the caller names.

A failed write is returned as a value naming the location the document was aimed at and the operating system's reason.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.atomic_writes import write_atomic
from nwcore.ports.receipt_write_failed import ReceiptWriteFailed
from nwcore.ports.receipt_written import ReceiptWritten


if TYPE_CHECKING:
    from collections.abc import Callable


class FileReceiptStore:
    def __init__(self, locate: Callable[[str], str]) -> None:
        self._locate = locate

    def write(self, subject: str, data: bytes) -> ReceiptWritten | ReceiptWriteFailed:
        location = str(Path(self._locate(subject)))
        try:
            write_atomic(Path(location), data)
        except OSError as error:
            return ReceiptWriteFailed(location, str(error))
        return ReceiptWritten(location)
