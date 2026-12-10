from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_key import AdrKey
    from nwcore.domain.documents.adr.pending_adr import PendingAdr


@dataclass(frozen=True)
class Superseded:
    successor: AdrKey | PendingAdr | str


def decode_status(status: str) -> str | Superseded:
    return (
        Superseded(status.removeprefix("Superseded by "))
        if status.startswith("Superseded by ")
        else status
    )
