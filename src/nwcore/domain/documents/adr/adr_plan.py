from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_description import AdrDescription
    from nwcore.domain.documents.adr.adr_key import AdrKey
    from nwcore.domain.documents.adr.pending_adr import PendingAdr


@dataclass(frozen=True)
class AdrPlan:
    entries: tuple[AdrDescription, ...]
    declared: tuple[AdrKey | PendingAdr, ...]
    released: tuple[AdrKey, ...] = ()
