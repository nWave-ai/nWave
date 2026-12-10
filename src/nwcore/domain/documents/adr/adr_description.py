from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.superseded import Superseded, decode_status


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_entry import AdrEntry
    from nwcore.domain.documents.adr.adr_key import AdrKey
    from nwcore.domain.documents.adr.pending_adr import PendingAdr
    from nwcore.domain.documents.adr.unavailable import Unavailable


@dataclass(frozen=True)
class AdrDescription:
    identity: AdrKey | PendingAdr
    body: tuple[str | Unavailable, ...] | None
    status: str | Superseded
    original: AdrEntry | None


def describe(entry: AdrEntry) -> AdrDescription:
    return AdrDescription(
        entry.key,
        entry.body,
        decode_status(entry.status),
        entry,
    )
