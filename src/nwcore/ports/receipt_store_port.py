"""The receipt store port: the one write a publication makes, of the bytes of one subject's receipt.

write replaces the receipt the store holds for the subject with data, or leaves that receipt as it was. A failure is a value
naming the location and the reason; the store raises nothing for it. The caller writes the published outputs before the
receipt, so a failed write leaves those outputs in place and the previous receipt intact.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwcore.ports.receipt_write_failed import ReceiptWriteFailed
    from nwcore.ports.receipt_written import ReceiptWritten


class ReceiptStorePort(Protocol):
    def write(
        self, subject: str, data: bytes
    ) -> ReceiptWritten | ReceiptWriteFailed: ...
