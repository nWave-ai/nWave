"""Publishes outputs and the receipt that covers them, in that order, through ports.

publish_outputs_and_receipt is the one publication path. It writes the outputs through the outputs port first; a receipt is
written only after they are written, so a failed receipt write leaves the outputs in place and the previous receipt intact.
The receipt's bytes are computed by the pure encoder before the one store call. This module imports only the domain and the
ports (ADR-CORE-002 A1); the adapters that perform the writes are passed in by the composition root.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar

from nwcore.domain.receipt.encode_receipt import encode_receipt
from nwcore.domain.receipt.receipt_encode_refused import ReceiptEncodeRefused
from nwcore.domain.receipt.uncovered_path import UncoveredPath
from nwcore.ports.outputs_write_failed import OutputsWriteFailed
from nwcore.ports.receipt_written import ReceiptWritten


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.documents.output_set import OutputSet
    from nwcore.domain.receipt.receipt import Receipt
    from nwcore.domain.receipt.receipt_layout import ReceiptLayout
    from nwcore.ports.outputs_written import OutputsWritten
    from nwcore.ports.receipt_store_port import ReceiptStorePort
    from nwcore.ports.receipt_write_failed import ReceiptWriteFailed


T = TypeVar("T")


@dataclass(frozen=True)
class Published(Generic[T]):
    """The outputs were written and reported value; receipt is the location written, or None when the receipt was not made."""

    value: T
    receipt: ReceiptWritten | None


def publish_receipt(
    store: ReceiptStorePort, layout: ReceiptLayout, receipt: Receipt
) -> ReceiptWritten | ReceiptWriteFailed | ReceiptEncodeRefused:
    encoded = encode_receipt(layout, receipt)
    if isinstance(encoded, ReceiptEncodeRefused):
        return encoded
    return store.write(receipt.subject, encoded)


def publish_outputs_and_receipt(
    write_outputs: Callable[[OutputSet], OutputsWritten[T] | OutputsWriteFailed],
    store: ReceiptStorePort,
    layout: ReceiptLayout,
    outputs: OutputSet,
    receipt_of: Callable[[OutputSet], Receipt | UncoveredPath],
) -> Published[T] | OutputsWriteFailed | ReceiptWriteFailed | ReceiptEncodeRefused:
    written = write_outputs(outputs)
    if isinstance(written, OutputsWriteFailed):
        return written
    built = receipt_of(outputs)
    if isinstance(built, UncoveredPath):
        return Published(written.value, None)
    outcome = publish_receipt(store, layout, built)
    if isinstance(outcome, ReceiptWritten):
        return Published(written.value, outcome)
    return outcome
