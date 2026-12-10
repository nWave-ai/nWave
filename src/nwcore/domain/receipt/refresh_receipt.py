"""The receipt re-pointed at the digests its typed write generated, or an UncoveredPath value naming the generated paths it does not cover.

A receipt that does not already cover every generated path is not refreshed, so a check that depends on it keeps refusing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.receipt.receipt import Receipt
from nwcore.domain.receipt.uncovered_path import UncoveredPath
from nwcore.record.record import Record


if TYPE_CHECKING:
    from collections.abc import Mapping


def refresh_receipt(receipt: Receipt, generated: Mapping) -> Receipt | UncoveredPath:
    uncovered = tuple(path for path in generated if path not in receipt.entries)
    if uncovered:
        return UncoveredPath(uncovered)
    return Receipt(
        receipt.subject,
        receipt.scope,
        receipt.anchor,
        Record(
            (path, generated.get(path, digest))
            for path, digest in receipt.entries.items()
        ),
    )
