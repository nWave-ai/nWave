"""Whether every path a receipt published still holds exactly the digest the receipt recorded."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.receipt.receipt import Receipt


def matches_disk(receipt: Receipt, current: Mapping) -> bool:
    return all(current.get(path) == digest for path, digest in receipt.entries.items())
