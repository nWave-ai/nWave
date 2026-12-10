"""Whether a path a receipt published differs now from its digest at the receipt's anchor."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.receipt.receipt import Receipt


def receipt_is_pending(receipt: Receipt, current: Mapping, at_anchor: Mapping) -> bool:
    return any(current.get(path) != at_anchor.get(path) for path in receipt.entries)
