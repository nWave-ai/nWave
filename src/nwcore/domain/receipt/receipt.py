"""A receipt: what one publication recorded for its subject, the anchor it was made at, and the digest of each entry it covers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.record.record import Record


@dataclass(frozen=True)
class Receipt:
    """The subject whose receipt this is, the scope it covers, the anchor it was made at, and entries mapping each published
    path to its digest, or to None when the path had no bytes."""

    subject: str
    scope: Record
    anchor: str
    entries: Record
