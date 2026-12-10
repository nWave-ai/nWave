"""The in-memory receipt store: the receipts it holds are a dict, and a write can be made to fail the way the disk fails.

It is the fake the publication tests drive. A failed write leaves the held receipt as it was and reports the reason, as the file
store does, so a test can observe that the previous receipt survives the failure.
"""

from __future__ import annotations

from nwcore.ports.receipt_write_failed import ReceiptWriteFailed
from nwcore.ports.receipt_written import ReceiptWritten


class MemoryReceiptStore:
    def __init__(self) -> None:
        self._held: dict[str, bytes] = {}
        self._failure: str | None = None

    def fail_with(self, reason: str) -> None:
        self._failure = reason

    def write(self, subject: str, data: bytes) -> ReceiptWritten | ReceiptWriteFailed:
        if self._failure is not None:
            return ReceiptWriteFailed(subject, self._failure)
        self._held[subject] = data
        return ReceiptWritten(subject)

    def held(self, subject: str) -> bytes | None:
        return self._held.get(subject)
