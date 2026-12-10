from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.unavailable import Unavailable


@dataclass(frozen=True)
class PendingAdr:
    """An operation's record, without a number or rendered representation."""

    position: int
    prefix: str | Unavailable
