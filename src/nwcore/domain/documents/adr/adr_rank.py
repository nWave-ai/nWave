from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.pending_adr import PendingAdr


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_description import AdrDescription


def adr_rank(entry: AdrDescription) -> tuple[int, int]:
    identity = entry.identity
    return (
        (1, identity.position)
        if isinstance(identity, PendingAdr)
        else (0, identity.number)
    )
